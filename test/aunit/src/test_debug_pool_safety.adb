pragma Ada_2022;
with Ada.Finalization;
with Ada.Unchecked_Deallocation;
with AUnit.Assertions;     use AUnit.Assertions;
with GNAT.Debug_Pools;
with Interfaces;           use Interfaces;
with Joint_Torque_Limiter; use Joint_Torque_Limiter;

package body Test_Debug_Pool_Safety is

   use type GNAT.Debug_Pools.Byte_Count;

   type Telemetry_Snapshot is record
      Sequence_Id  : Unsigned_64 := 0;
      Timestamp_Ns : Unsigned_64 := 0;
      Torques_Nm   : Torque_Array := [others => 0.0];
   end record;

   Checked_Pool : GNAT.Debug_Pools.Debug_Pool;

   type Snapshot_Pool_Access is access Telemetry_Snapshot;
   for Snapshot_Pool_Access'Storage_Pool use Checked_Pool;

   --  SAFETY: Snapshot_Pool_Access is bound exclusively to GNAT.Debug_Pools.Debug_Pool
   --  and reclaimed idempotently by Scoped_Snapshot_Guard.Finalize.
   procedure Free_Snapshot is new
     Ada.Unchecked_Deallocation (Object => Telemetry_Snapshot, Name => Snapshot_Pool_Access);

   package Scoped_Guards is

      type Scoped_Snapshot_Guard is tagged limited private
      with
        Default_Initial_Condition => not Is_Active (Scoped_Snapshot_Guard),
        Type_Invariant            => Guard_Invariant (Scoped_Snapshot_Guard);

      function Is_Active (Guard : Scoped_Snapshot_Guard) return Boolean;
      function Guard_Invariant (Guard : Scoped_Snapshot_Guard) return Boolean;

      procedure Acquire (Guard : in out Scoped_Snapshot_Guard; Initial : Telemetry_Snapshot)
      with Pre => not Guard.Is_Active, Post => Guard.Is_Active;

      function Value (Guard : Scoped_Snapshot_Guard) return Telemetry_Snapshot
      with Pre => Guard.Is_Active;

      procedure Update (Guard : in out Scoped_Snapshot_Guard; Next_Val : Telemetry_Snapshot)
      with Pre => Guard.Is_Active, Post => Guard.Is_Active;

      procedure Release (Guard : in out Scoped_Snapshot_Guard)
      with Post => not Guard.Is_Active;

   private

      type Scoped_Snapshot_Guard is new Ada.Finalization.Limited_Controlled with record
         Ptr      : Snapshot_Pool_Access := null;
         Owns_Ptr : Boolean := False;
      end record;

      overriding
      procedure Finalize (Guard : in out Scoped_Snapshot_Guard);

   end Scoped_Guards;

   package body Scoped_Guards is

      function Is_Active (Guard : Scoped_Snapshot_Guard) return Boolean
      is (Guard.Owns_Ptr and then Guard.Ptr /= null);

      function Guard_Invariant (Guard : Scoped_Snapshot_Guard) return Boolean
      is (Guard.Owns_Ptr = (Guard.Ptr /= null));

      procedure Acquire (Guard : in out Scoped_Snapshot_Guard; Initial : Telemetry_Snapshot) is
      begin
         Guard.Ptr := new Telemetry_Snapshot'(Initial);
         Guard.Owns_Ptr := True;
      end Acquire;

      function Value (Guard : Scoped_Snapshot_Guard) return Telemetry_Snapshot
      is (Guard.Ptr.all);

      procedure Update (Guard : in out Scoped_Snapshot_Guard; Next_Val : Telemetry_Snapshot) is
      begin
         Guard.Ptr.all := Next_Val;
      end Update;

      procedure Reclaim_Internal (Guard : in out Scoped_Snapshot_Guard) is
      begin
         if Guard.Owns_Ptr and then Guard.Ptr /= null then
            Free_Snapshot (Guard.Ptr);
            Guard.Owns_Ptr := False;
         end if;
      end Reclaim_Internal;

      procedure Release (Guard : in out Scoped_Snapshot_Guard) is
      begin
         Reclaim_Internal (Guard);
      end Release;

      overriding
      procedure Finalize (Guard : in out Scoped_Snapshot_Guard) is
      begin
         Reclaim_Internal (Guard);
      end Finalize;

   end Scoped_Guards;

   overriding
   function Name (T : Test_Case) return AUnit.Message_String is
      pragma Unreferenced (T);
   begin
      return AUnit.Format ("Ada2022.Debug_Pools.RAII_Safety");
   end Name;

   overriding
   procedure Register_Tests (T : in out Test_Case) is
      use AUnit.Test_Cases.Registration;
   begin
      Register_Routine
        (T,
         Test_Scoped_Raii_Zero_Leak'Access,
         "Test GNAT.Debug_Pools + Limited_Controlled Scope-Exit Zero Leak");
      Register_Routine
        (T,
         Test_Explicit_Release_Idempotent_Finalize'Access,
         "Test Explicit Release and Idempotent Finalize (Zero Double-Free)");
      Register_Routine
        (T,
         Test_Batch_Allocations_Zero_Water_Mark'Access,
         "Test Multi-Iteration Scoped Pool Allocations Zero Current_Water_Mark");
   end Register_Tests;

   procedure Test_Scoped_Raii_Zero_Leak (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Baseline_Bytes : constant GNAT.Debug_Pools.Byte_Count :=
        GNAT.Debug_Pools.Current_Water_Mark (Checked_Pool);
      Sample         : constant Telemetry_Snapshot :=
        (Sequence_Id => 1, Timestamp_Ns => 1_000_000, Torques_Nm => [others => 12.5]);
   begin
      Assert (Baseline_Bytes = 0, "Debug_Pool must start at 0 allocated bytes");

      declare
         Guard : Scoped_Guards.Scoped_Snapshot_Guard;
      begin
         Assert (not Guard.Is_Active, "Guard inactive prior to Acquire");
         Guard.Acquire (Initial => Sample);
         Assert (Guard.Is_Active, "Guard active after Acquire");
         Assert
           (GNAT.Debug_Pools.Current_Water_Mark (Checked_Pool) > 0,
            "Debug_Pool must record live allocation inside RAII scope");
         Assert (Guard.Value.Sequence_Id = 1, "Allocated payload must preserve Sequence_Id");
         Assert
           ((for all S of Guard.Value.Torques_Nm => S = 12.5),
            "Allocated payload must preserve Torques_Nm");
      end;

      Assert
        (GNAT.Debug_Pools.High_Water_Mark (Checked_Pool) > 0,
         "Debug_Pool High_Water_Mark must confirm heap allocation occurred");
      Assert
        (GNAT.Debug_Pools.Current_Water_Mark (Checked_Pool) = 0,
         "Limited_Controlled Finalize must reclaim 100% of bytes on scope exit");
   end Test_Scoped_Raii_Zero_Leak;

   procedure Test_Explicit_Release_Idempotent_Finalize (T : in out AUnit.Test_Cases.Test_Case'Class)
   is
      pragma Unreferenced (T);
      Base_Snap : constant Telemetry_Snapshot :=
        (Sequence_Id => 10, Timestamp_Ns => 2_000_000, Torques_Nm => [others => 5.0]);
   begin
      declare
         Guard   : Scoped_Guards.Scoped_Snapshot_Guard;
         Current : Telemetry_Snapshot;
      begin
         Guard.Acquire (Initial => Base_Snap);
         Current := Guard.Value;
         Current := (Current with delta Sequence_Id => Current.Sequence_Id + 1);
         Guard.Update (Next_Val => Current);
         Assert (Guard.Value.Sequence_Id = 11, "Updated snapshot Sequence_Id should be 11");

         Guard.Release;
         Assert (not Guard.Is_Active, "Guard must report inactive after explicit Release");
         Assert
           (GNAT.Debug_Pools.Current_Water_Mark (Checked_Pool) = 0,
            "Explicit Release must return Current_Water_Mark to 0");
      end;

      Assert
        (GNAT.Debug_Pools.Current_Water_Mark (Checked_Pool) = 0,
         "Scope-exit Finalize after explicit Release must remain idempotent with 0 leaked bytes");
   end Test_Explicit_Release_Idempotent_Finalize;

   procedure Test_Batch_Allocations_Zero_Water_Mark (T : in out AUnit.Test_Cases.Test_Case'Class) is
      pragma Unreferenced (T);
      Seq_Counter : Unsigned_64 := 0;
   begin
      for Iter in 1 .. 16 loop
         Seq_Counter := @ + 1;
         declare
            Guard : Scoped_Guards.Scoped_Snapshot_Guard;
            Snap  : constant Telemetry_Snapshot :=
              (Sequence_Id  => Seq_Counter,
               Timestamp_Ns => Unsigned_64 (Iter) * 1_000_000,
               Torques_Nm   => [others => 1.0]);
         begin
            Guard.Acquire (Initial => Snap);
            Assert (Guard.Value.Sequence_Id = Seq_Counter, "Batch allocation sequence match");
         end;
      end loop;

      Assert (Seq_Counter = 16, "Completed 16 scoped allocation cycles");
      Assert
        (GNAT.Debug_Pools.Current_Water_Mark (Checked_Pool) = 0,
         "Debug_Pool Current_Water_Mark must equal 0 after 16 RAII scopes");
   end Test_Batch_Allocations_Zero_Water_Mark;

end Test_Debug_Pool_Safety;
