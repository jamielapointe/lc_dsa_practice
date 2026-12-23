"""Shared GPR, ADC, CMake 4.5+, Markdown, and custom-track scaffolding templates."""

import re
import textwrap
from typing import TYPE_CHECKING

from scripts.tools.spark_practice_models import (
    ACAA_ADA22_AMD1_URL,
    ACAA_ADA22_LRM_TOC_URL,
    ADACORE_SPARK_RM_URL,
    ADACORE_SPARK_UG_URL,
    CurriculumModule,
    ExerciseFile,
    RequirementItem,
    SyntaxDeltaRow,
    TrackName,
)


if TYPE_CHECKING:
    from collections.abc import Sequence


_SLUG_TOKEN_RE = re.compile(r"[^a-z0-9]+")
_PREFIX_TOKEN_RE = re.compile(r"[^A-Z0-9]+")
_MIN_ACRONYM_LEN = 3


def normalize_slug(raw_slug: str) -> str:
    """Normalize a user-supplied exercise identifier into a valid snake_case slug.

    Args:
        raw_slug: Raw user slug or identifier string.

    Returns:
        Lowercase snake_case slug without leading or trailing underscores.

    Raises:
        ValueError: If the normalized slug is empty or lacks alphabetic characters.
    """
    cleaned = _SLUG_TOKEN_RE.sub("_", raw_slug.strip().lower()).strip("_")
    if not cleaned or not any(ch.isalpha() for ch in cleaned):
        raise ValueError(
            f"Invalid exercise slug {raw_slug!r}; must contain ASCII letters."
        )
    return cleaned


def derive_ada_package_name(slug: str) -> str:
    """Convert a snake_case slug into a GNAT-style ``Ada_Package_Name``.

    Args:
        slug: Normalized snake_case slug (optionally prefixed with digits).

    Returns:
        Valid Ada 2022 package identifier in ``Mixed_Case_With_Underscores``.
    """
    tokens = [tok for tok in slug.split("_") if tok and not tok.isdigit()]
    if not tokens:
        tokens = ["Custom", "Safety", "Gate"]
    joined = "_".join(tok.capitalize() for tok in tokens)
    if not joined[0].isalpha():
        return f"Custom_{joined}"
    return joined


def derive_prefix(slug: str, explicit_prefix: str | None = None) -> str:
    """Derive a concise uppercase requirement ID prefix such as ``AV`` or ``TTC``.

    Args:
        slug: Normalized exercise slug.
        explicit_prefix: Optional user-provided ``--prefix`` override.

    Returns:
        Uppercase alphanumeric prefix string between 2 and 10 characters.

    Raises:
        ValueError: If ``explicit_prefix`` does not begin with an ASCII letter.
    """
    if explicit_prefix is not None:
        cleaned = _PREFIX_TOKEN_RE.sub("", explicit_prefix.strip().upper())
        if not cleaned or not cleaned[0].isalpha():
            raise ValueError(
                f"Invalid --prefix {explicit_prefix!r}; must start with A-Z."
            )
        return cleaned[:10]

    tokens = [tok for tok in slug.split("_") if tok and not tok.isdigit()]
    if not tokens:
        return "CUSTOM"
    if len(tokens) == 1:
        return tokens[0].upper()[:8]
    acronym = "".join(tok[0].upper() for tok in tokens[:6])
    return acronym if len(acronym) >= _MIN_ACRONYM_LEN else tokens[0].upper()[:6]


def render_alire_toml(
    *,
    slug: str,
    title: str,
    uses_sparklib: bool = False,
) -> str:
    """Render ``alire.toml`` for standalone GNAT FSF 16 & GNATprove >= 16.2.0 katas.

    Args:
        slug: Normalized exercise slug.
        title: Human-readable exercise title.
        uses_sparklib: Whether to declare ``sparklib = "^16.1.0"``.

    Returns:
        UTF-8 ``alire.toml`` crate manifest text.
    """
    crate_name = f"kata_{slug}" if slug[0].isdigit() else slug
    clean_title = title.replace('"', "'")
    sparklib_dep = 'sparklib = "^16.1.0"\n' if uses_sparklib else ""
    return (
        f'name = "{crate_name}"\n'
        f'description = "OS-agnostic SPARK Ada 2022 robotics & AV kata: {clean_title}"\n'
        'version = "0.1.0-dev"\n'
        'authors = ["lc_dsa_practice SPARK Practice"]\n'
        'maintainers = ["Jamie LaPointe <jamielapointe@users.noreply.github.com>"]\n'
        'maintainers-logins = ["jamielapointe"]\n'
        'licenses = "MIT"\n'
        'project-files = ["practice.gpr"]\n'
        "\n"
        "[gpr-set-externals]\n"
        'SPARKLIB_MODE = "light"\n'
        'SPARKLIB_BUILD = "Production"\n'
        "\n"
        "[[depends-on]]\n"
        "# Linux (x86_64/aarch64): gnat_native=16.1.0+; macOS 27.0+ aarch64: gnat_native=16.2.0-pre0+.\n"
        'gnat = ">=16.1"\n'
        'gnatprove = ">=16.2.0"\n'
        f"{sparklib_dep}"
    )


def render_gnat_practice_adc() -> str:
    """Render high-integrity ``gnat_practice.adc`` configuration pragmas.

    Returns:
        UTF-8 Ada configuration pragma text enforcing Ada 2022, SPARK, and Jorvik.
    """
    return (
        "--  High-Integrity SPARK Ada 2022 Local Configuration Pragmas\n"
        "pragma Ada_2022;\n"
        "pragma SPARK_Mode (On);\n"
        "\n"
        "pragma Profile (Jorvik);\n"
        "pragma Partition_Elaboration_Policy (Sequential);\n"
        "\n"
        "pragma Restrictions (No_Allocators);\n"
        "pragma Restrictions (No_Local_Allocators);\n"
        "pragma Restrictions (No_Anonymous_Allocators);\n"
        "pragma Restrictions (No_Implicit_Heap_Allocations);\n"
        "pragma Restrictions (No_Secondary_Stack);\n"
        "pragma Restrictions (No_Finalization);\n"
        "pragma Restrictions (No_Exception_Propagation);\n"
        "pragma Restrictions (No_Recursion);\n"
        "pragma Restrictions (No_Access_Subprograms);\n"
        "pragma Restrictions (No_Unchecked_Deallocation);\n"
        "\n"
        "pragma Assertion_Policy\n"
        "  (Post           => Ignore,\n"
        "   Contract_Cases => Ignore,\n"
        "   Loop_Invariant => Ignore,\n"
        "   Ghost          => Ignore);\n"
        "pragma Overflow_Mode (General => Strict, Assertions => Minimized);\n"
    )


def render_gnat_test_adc() -> str:
    """Render ``gnat_test.adc`` configuration pragmas for the AUnit test harness.

    Returns:
        UTF-8 Ada configuration pragma text enabling scalar poisoning and assertions for AUnit.
    """
    return (
        "--  Local configuration pragmas for 4-tier AUnit test harness\n"
        "pragma Ada_2022;\n"
        "pragma Initialize_Scalars;\n"
        "pragma Assertion_Policy (Check);\n"
        "pragma Assertion_Policy\n"
        "  (Post           => Ignore,\n"
        "   Contract_Cases => Ignore,\n"
        "   Loop_Invariant => Ignore,\n"
        "   Ghost          => Ignore);\n"
        "pragma Overflow_Mode (General => Strict, Assertions => Eliminated);\n"
    )


def render_practice_gpr(
    *,
    ada_unit_names: Sequence[str],
    uses_sparklib: bool = False,
    standalone_library: bool = False,
) -> str:
    """Render ``practice.gpr`` for pure SPARK packages or Stand-Alone FFI libraries.

    Args:
        ada_unit_names: Exported Ada package names for ``Library_Interface``.
        uses_sparklib: Whether to prepend ``with "sparklib.gpr";``.
        standalone_library: Emit Stand-Alone static library attributes for C/C++ FFI.

    Returns:
        Complete ``practice.gpr`` file contents.
    """
    with_header = 'with "sparklib.gpr";\n\n' if uses_sparklib else ""
    quoted_units = ",\n       ".join(f'"{unit}"' for unit in ada_unit_names)
    lib_section = (
        "\n"
        '   for Library_Name use "practice_spark";\n'
        '   for Library_Kind use "static";\n'
        '   for Library_Dir use "lib/" & Assertions;\n'
        '   for Library_Ali_Dir use "lib/" & Assertions;\n'
        "   for Library_Interface use\n"
        f"      ({quoted_units});\n"
        '   for Library_Auto_Init use "True";\n'
        if standalone_library
        else ""
    )
    return (
        f"{with_header}"
        "project Practice is\n"
        "\n"
        '   type Assertion_Mode_Type is ("Check", "Ignore");\n'
        "   Assertions : Assertion_Mode_Type :=\n"
        '     external ("PRACTICE_ASSERTIONS", "Check");\n'
        "\n"
        '   for Languages use ("Ada");\n'
        '   for Source_Dirs use ("src");\n'
        '   for Object_Dir use "obj/" & Assertions & "/lib";\n'
        '   for Create_Missing_Dirs use "True";\n'
        f"{lib_section}"
        "\n"
        "   Common_Ada_Switches :=\n"
        '     ("-gnat2022",\n'
        '      "-gnatW8",\n'
        '      "-gnatwa",\n'
        '      "-gnatwe",\n'
        '      "-gnatw.X",\n'
        '      "-gnatVa",\n'
        '      "-gnato11",\n'
        '      "-ffp-contract=off",\n'
        '      "-gnaty3aAbBcefhiIklnOprStux",\n'
        '      "-gnatyM100",\n'
        '      "-fstack-usage",\n'
        '      "-Wstack-usage=4096",\n'
        '      "-fcallgraph-info=su,da",\n'
        '      "-gnatR2jms",\n'
        '      "-fPIC",\n'
        '      "-O2",\n'
        '      "-g");\n'
        "\n"
        "   package Compiler is\n"
        '      for Local_Configuration_Pragmas use "gnat_practice.adc";\n'
        "\n"
        "      case Assertions is\n"
        '         when "Check" =>\n'
        '            for Default_Switches ("Ada") use\n'
        '              Common_Ada_Switches & ("-gnata");\n'
        '         when "Ignore" =>\n'
        '            for Default_Switches ("Ada") use Common_Ada_Switches;\n'
        "      end case;\n"
        "   end Compiler;\n"
        "\n"
        "   package Prove is\n"
        '      for Proof_Switches ("Ada") use\n'
        '        ("--mode=all",\n'
        '         "--level=2",\n'
        '         "--prover=cvc5,z3,altergo",\n'
        '         "--checks-as-errors=on",\n'
        '         "--proof-warnings=on",\n'
        '         "--warnings=error",\n'
        '         "--report=all",\n'
        '         "-j0");\n'
        "   end Prove;\n"
        "\n"
        "   package Format is\n"
        '      for Width ("Ada") use "100";\n'
        '      for Indentation ("Ada") use "3";\n'
        "   end Format;\n"
        "\n"
        "end Practice;\n"
    )


def render_practice_tests_gpr() -> str:
    """Render ``practice_tests.gpr`` building the 4-tier AUnit test executable.

    Returns:
        Complete ``practice_tests.gpr`` file contents.
    """
    return (
        'with "aunit.gpr";\n'
        'with "practice.gpr";\n'
        "\n"
        "project Practice_Tests is\n"
        "\n"
        '   type Assertion_Mode_Type is ("Check", "Ignore");\n'
        "   Assertions : Assertion_Mode_Type :=\n"
        '     external ("PRACTICE_ASSERTIONS", "Check");\n'
        "\n"
        '   for Languages use ("Ada");\n'
        '   for Source_Dirs use ("tests");\n'
        '   for Object_Dir use "obj/" & Assertions & "/aunit";\n'
        '   for Exec_Dir use "bin";\n'
        '   for Create_Missing_Dirs use "True";\n'
        '   for Main use ("practice_test_runner.adb");\n'
        "\n"
        "   package Compiler is\n"
        '      for Local_Configuration_Pragmas use "gnat_test.adc";\n'
        "\n"
        '      for Default_Switches ("Ada") use\n'
        '        ("-gnat2022",\n'
        '         "-gnatW8",\n'
        '         "-gnatwa",\n'
        '         "-gnatwe",\n'
        '         "-gnata",\n'
        '         "-gnateE",\n'
        '         "-gnato13",\n'
        '         "-ffp-contract=off",\n'
        '         "-gnatVa",\n'
        '         "-gnaty3aAbBcefhiIklnOprStux",\n'
        '         "-gnatyM100",\n'
        '         "-fstack-usage",\n'
        '         "-Wstack-usage=16384",\n'
        '         "-gnatR2jms",\n'
        '         "-g");\n'
        "   end Compiler;\n"
        "\n"
        "   package Binder is\n"
        '      for Switches ("Ada") use ("-Es", "-Sin", "-t");\n'
        "   end Binder;\n"
        "\n"
        "   package Format is\n"
        '      for Width ("Ada") use "100";\n'
        '      for Indentation ("Ada") use "3";\n'
        "   end Format;\n"
        "\n"
        "end Practice_Tests;\n"
    )


def render_aunit_runner_and_suite(test_pkg_name: str) -> tuple[ExerciseFile, ...]:
    """Render standard AUnit runner and suite wrapper files around ``test_pkg_name``.

    Args:
        test_pkg_name: Ada package name of the module's ``AUnit.Test_Cases`` unit.

    Returns:
        Tuple containing ``practice_suite.ads``, ``practice_suite.adb``, and runner.
    """
    suite_ads = (
        "pragma Ada_2022;\n"
        "with AUnit.Test_Suites;\n"
        "\n"
        "package Practice_Suite is\n"
        "   function Suite return AUnit.Test_Suites.Access_Test_Suite;\n"
        "end Practice_Suite;\n"
    )
    suite_adb = (
        "pragma Ada_2022;\n"
        f"with {test_pkg_name};\n"
        "\n"
        "package body Practice_Suite is\n"
        "\n"
        f"   Case_Instance : aliased {test_pkg_name}.Test_Case;\n"
        "\n"
        "   function Suite return AUnit.Test_Suites.Access_Test_Suite is\n"
        "      Result : constant AUnit.Test_Suites.Access_Test_Suite := AUnit.Test_Suites.New_Suite;\n"
        "   begin\n"
        "      Result.Add_Test (Case_Instance'Access);\n"
        "      return Result;\n"
        "   end Suite;\n"
        "\n"
        "end Practice_Suite;\n"
    )
    runner_adb = (
        "pragma Ada_2022;\n"
        "with Ada.Command_Line;\n"
        "with AUnit;\n"
        "with AUnit.Reporter.Text;\n"
        "with AUnit.Run;\n"
        "with Practice_Suite;\n"
        "\n"
        "procedure Practice_Test_Runner is\n"
        "   use type AUnit.Status;\n"
        "   function Run is new AUnit.Run.Test_Runner_With_Status (Practice_Suite.Suite);\n"
        "   Reporter : AUnit.Reporter.Text.Text_Reporter;\n"
        "   Outcome  : AUnit.Status;\n"
        "begin\n"
        "   Outcome := Run (Reporter);\n"
        "   if Outcome /= AUnit.Success then\n"
        "      Ada.Command_Line.Set_Exit_Status (Ada.Command_Line.Failure);\n"
        "   end if;\n"
        "end Practice_Test_Runner;\n"
    )
    return (
        ExerciseFile(relative_path="tests/practice_suite.ads", content=suite_ads),
        ExerciseFile(relative_path="tests/practice_suite.adb", content=suite_adb),
        ExerciseFile(
            relative_path="tests/practice_test_runner.adb",
            content=runner_adb,
        ),
    )


def render_polyglot_cmake(
    *,
    project_name: str,
    c23_sources: Sequence[str],
    cpp23_sources: Sequence[str],
    gtest_sources: Sequence[str],
    include_dirs: Sequence[str],
) -> str:
    """Render an OS-agnostic CMake 4.5+ build file linking SPARK + C23/C++23 + GTest.

    Args:
        project_name: CMake project identifier.
        c23_sources: Relative paths to ISO C23 ``.c`` translation units.
        cpp23_sources: Relative paths to ISO C++23 ``.cpp`` translation units.
        gtest_sources: Relative paths to C++23 GoogleTest ``.cpp`` files.
        include_dirs: Relative include directory paths.

    Returns:
        Complete ``CMakeLists.txt`` text adhering to CMake 4.5+ target practices.
    """
    inc_joined = " ".join(f'"${{CMAKE_CURRENT_SOURCE_DIR}}/{d}"' for d in include_dirs)
    gtest_joined = "\n        ".join(
        f'"${{CMAKE_CURRENT_SOURCE_DIR}}/{src}"' for src in gtest_sources
    )

    c23_block = ""
    c23_link = ""
    if c23_sources:
        c23_files = "\n        ".join(
            f'"${{CMAKE_CURRENT_SOURCE_DIR}}/{src}"' for src in c23_sources
        )
        c23_block = (
            "add_library(practice_c23 STATIC\n"
            f"        {c23_files}\n"
            ")\n"
            f"target_include_directories(practice_c23 PUBLIC {inc_joined})\n"
            "target_compile_options(practice_c23 PRIVATE\n"
            "    -Wall -Wextra -Wpedantic -Werror\n"
            "    -Wstrict-prototypes -Wmissing-prototypes\n"
            "    -Wconversion -Wsign-conversion -Wshadow -Wvla\n"
            "    -ftrivial-auto-var-init=zero\n"
            ")\n\n"
        )
        c23_link = "    practice_c23\n"

    cpp23_block = ""
    cpp23_link = ""
    if cpp23_sources:
        cpp23_files = "\n        ".join(
            f'"${{CMAKE_CURRENT_SOURCE_DIR}}/{src}"' for src in cpp23_sources
        )
        cpp23_block = (
            "add_library(practice_cpp23 STATIC\n"
            f"        {cpp23_files}\n"
            ")\n"
            f"target_include_directories(practice_cpp23 PUBLIC {inc_joined})\n"
            "target_compile_options(practice_cpp23 PRIVATE\n"
            "    -fno-exceptions -fno-rtti\n"
            "    -Wall -Wextra -Wpedantic -Werror\n"
            "    -Wconversion -Wsign-conversion -Wshadow\n"
            ")\n"
            + (
                "target_link_libraries(practice_cpp23 PUBLIC practice_c23)\n"
                if c23_sources
                else ""
            )
            + "\n"
        )
        cpp23_link = "    practice_cpp23\n"

    return (
        "cmake_minimum_required(VERSION 4.5)\n"
        "\n"
        'if(NOT DEFINED ENV{CCACHE_DIR} OR "$ENV{CCACHE_DIR}" MATCHES "^~" '
        'OR NOT IS_ABSOLUTE "$ENV{CCACHE_DIR}")\n'
        '    set(ENV{CCACHE_DIR} "${CMAKE_CURRENT_BINARY_DIR}/.ccache")\n'
        "endif()\n"
        "\n"
        f"project({project_name} VERSION 0.1.0 LANGUAGES C CXX)\n"
        "\n"
        "set(CMAKE_C_STANDARD 23)\n"
        "set(CMAKE_C_STANDARD_REQUIRED ON)\n"
        "set(CMAKE_C_EXTENSIONS OFF)\n"
        "\n"
        "set(CMAKE_CXX_STANDARD 23)\n"
        "set(CMAKE_CXX_STANDARD_REQUIRED ON)\n"
        "set(CMAKE_CXX_EXTENSIONS OFF)\n"
        "set(CMAKE_CXX_SCAN_FOR_MODULES OFF)\n"
        "set(CMAKE_EXPORT_COMPILE_COMMANDS ON)\n"
        "\n"
        'set(PRACTICE_ASSERTIONS "Check" CACHE STRING '
        '"Ada assertion mode (Check or Ignore)")\n'
        'set(AEGIS_ALIRE_WORKSPACE "${CMAKE_CURRENT_SOURCE_DIR}" CACHE PATH '
        '"Path to Alire workspace root containing alire.toml")\n'
        "\n"
        "find_program(\n"
        "    ALIRE_EXECUTABLE\n"
        "    NAMES alr\n"
        "    HINTS\n"
        '        "$ENV{HOME}/.local/bin"\n'
        '        "/opt/homebrew/bin"\n'
        '        "/usr/local/bin"\n'
        "    REQUIRED\n"
        ")\n"
        "\n"
        'set(_alire_ws "${AEGIS_ALIRE_WORKSPACE}")\n'
        'while(NOT (EXISTS "${_alire_ws}/alire.toml" '
        'AND (EXISTS "${_alire_ws}/alire" OR EXISTS "${_alire_ws}/pixi.toml")))\n'
        '    get_filename_component(_parent_ws "${_alire_ws}" DIRECTORY)\n'
        '    if("${_parent_ws}" STREQUAL "${_alire_ws}")\n'
        '        set(_alire_ws "${AEGIS_ALIRE_WORKSPACE}")\n'
        "        break()\n"
        "    endif()\n"
        '    set(_alire_ws "${_parent_ws}")\n'
        "endwhile()\n"
        "\n"
        'if(EXISTS "${_alire_ws}/spark_katas.gpr")\n'
        "    execute_process(\n"
        '        COMMAND "${ALIRE_EXECUTABLE}" --non-interactive build --validation\n'
        '        WORKING_DIRECTORY "${_alire_ws}"\n'
        "        OUTPUT_QUIET\n"
        "        ERROR_QUIET\n"
        "    )\n"
        "else()\n"
        "    execute_process(\n"
        '        COMMAND "${ALIRE_EXECUTABLE}" --non-interactive build --stop-after=post-fetch\n'
        '        WORKING_DIRECTORY "${_alire_ws}"\n'
        "        OUTPUT_QUIET\n"
        "        ERROR_QUIET\n"
        "    )\n"
        "endif()\n"
        "\n"
        "execute_process(\n"
        '    COMMAND "${ALIRE_EXECUTABLE}" --non-interactive exec -- gnatls -v\n'
        '    WORKING_DIRECTORY "${_alire_ws}"\n'
        "    OUTPUT_VARIABLE _gnatls_out\n"
        "    ERROR_QUIET\n"
        ")\n"
        "\n"
        'if(_gnatls_out MATCHES "([^ \\r\\n]+adalib)")\n'
        '    set(_alire_adalib_dir "${CMAKE_MATCH_1}")\n'
        "else()\n"
        '    message(FATAL_ERROR "Failed to locate GNAT adalib via alr exec gnatls")\n'
        "endif()\n"
        "\n"
        "find_library(\n"
        "    GNAT_RUNTIME_LIB\n"
        "    NAMES libgnat_pic.a libgnat.a gnat\n"
        '    PATHS "${_alire_adalib_dir}"\n'
        "    NO_DEFAULT_PATH\n"
        "    REQUIRED\n"
        ")\n"
        "find_library(\n"
        "    GNARL_RUNTIME_LIB\n"
        "    NAMES libgnarl_pic.a libgnarl.a gnarl\n"
        '    PATHS "${_alire_adalib_dir}"\n'
        "    NO_DEFAULT_PATH\n"
        ")\n"
        "\n"
        "set(PRACTICE_SPARK_ARCHIVE "
        '"${CMAKE_CURRENT_SOURCE_DIR}/lib/${PRACTICE_ASSERTIONS}/libpractice_spark.a")\n'
        'file(GLOB _ada_sources CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/src/*.ad[sb]")\n'
        "\n"
        "add_custom_command(\n"
        '    OUTPUT "${PRACTICE_SPARK_ARCHIVE}"\n'
        "    COMMAND\n"
        '        "${ALIRE_EXECUTABLE}" --non-interactive exec --\n'
        '        gprbuild -P "${CMAKE_CURRENT_SOURCE_DIR}/practice.gpr" -p\n'
        '        "-XPRACTICE_ASSERTIONS=${PRACTICE_ASSERTIONS}"\n'
        '    WORKING_DIRECTORY "${_alire_ws}"\n'
        "    DEPENDS\n"
        '        "${CMAKE_CURRENT_SOURCE_DIR}/practice.gpr"\n'
        '        "${CMAKE_CURRENT_SOURCE_DIR}/gnat_practice.adc"\n'
        "        ${_ada_sources}\n"
        '    COMMENT "Building Stand-Alone SPARK Ada 2022 static library"\n'
        "    VERBATIM\n"
        ")\n"
        "add_custom_target(practice_spark_build ALL DEPENDS "
        '"${PRACTICE_SPARK_ARCHIVE}")\n'
        "\n"
        "add_library(practice_spark STATIC IMPORTED GLOBAL)\n"
        "set_target_properties(\n"
        "    practice_spark\n"
        '    PROPERTIES IMPORTED_LOCATION "${PRACTICE_SPARK_ARCHIVE}"\n'
        ")\n"
        "add_dependencies(practice_spark practice_spark_build)\n"
        "\n"
        f"{c23_block}"
        f"{cpp23_block}"
        "find_package(Threads REQUIRED)\n"
        "find_package(GTest CONFIG REQUIRED)\n"
        "enable_testing()\n"
        "\n"
        "add_executable(practice_gtest_runner\n"
        f"        {gtest_joined}\n"
        ")\n"
        f"target_include_directories(practice_gtest_runner PRIVATE {inc_joined})\n"
        "target_compile_options(practice_gtest_runner PRIVATE\n"
        "    -Wall -Wextra -Wpedantic -Werror\n"
        ")\n"
        "target_link_libraries(practice_gtest_runner PRIVATE\n"
        f"{cpp23_link}"
        f"{c23_link}"
        '    "$<LINK_LIBRARY:WHOLE_ARCHIVE,practice_spark>"\n'
        f"{c23_link}"
        "    GTest::gtest_main\n"
        '    "${GNAT_RUNTIME_LIB}"\n'
        "    $<$<BOOL:${GNARL_RUNTIME_LIB}>:${GNARL_RUNTIME_LIB}>\n"
        "    Threads::Threads\n"
        "    ${CMAKE_DL_LIBS}\n"
        ")\n"
        "if(UNIX AND NOT APPLE)\n"
        "    target_link_libraries(practice_gtest_runner PRIVATE m)\n"
        "endif()\n"
        "\n"
        "add_test(NAME practice_gtest COMMAND practice_gtest_runner)\n"
    )


def _wrap_md_line(text: str, *, prefix: str = "", continuation: str = "") -> str:
    """Wrap a Markdown bullet or paragraph cleanly within 116 columns.

    Returns:
        Wrapped string respecting ``prefix`` and ``continuation`` indents.
    """
    return textwrap.fill(
        text,
        width=116,
        initial_indent=prefix,
        subsequent_indent=continuation,
        break_long_words=False,
        break_on_hyphens=False,
    )


def render_spec_markdown(module: CurriculumModule) -> str:
    """Render traceable ``SPEC.md`` for a practice exercise (`<= 120` cols GFM).

    Args:
        module: Curriculum or custom exercise specification.

    Returns:
        Formatted ``SPEC.md`` contents.
    """
    lines: list[str] = [
        f"# {module.module_id} — {module.title}",
        "",
        f"- **Slug**: `{module.slug}`",
        f"- **Track**: `{module.track}`",
        f"- **Target SPARK Assurance Tier**: **{module.assurance_tier}**",
        f"- **Requirement Prefix**: `{module.prefix}`",
        "",
        "## 1. OS-Agnostic Physical Robotics / Autonomous Vehicle Scenario",
        "",
        _wrap_md_line(module.scenario_summary),
        "",
        "## 2. Formal Verification & Language Focus",
        "",
        _wrap_md_line(module.spark_focus),
        "",
        "## 3. Traceable Safety Requirements",
        "",
        "| Requirement ID | Safety & Functional Contract | Verification Oracle |",
        "| :--- | :--- | :--- |",
    ]
    lines.extend(
        f"| `{req.req_id}` | {req.summary} | {req.verification} |"
        for req in module.requirements
    )

    lines.extend([
        "",
        "## 4. Common Engineering Trap",
        "",
        _wrap_md_line(module.common_trap),
        "",
        "## 5. Strict Red-Green-Gold Verification Commands",
        "",
        "```bash",
        "# 1. Confirm clean red-phase compilation and failing 4-tier tests:",
        f"pixi run spark-practice verify {module.slug} --phase red",
        "",
        "# 2. After implementing your solution, prove VCs and pass all 4 test tiers:",
        f"pixi run spark-practice verify {module.slug} --phase green --level 4",
        "```",
        "",
        "## 6. Authoritative AdaCore SPARK & ACAA Ada 2022 Citations",
        "",
        f"- **SPARK 2014 User's Guide (`FSF 16: SPARK 25 + 26`)**: <{ADACORE_SPARK_UG_URL}>",
    ])
    lines.extend(
        _wrap_md_line(cite, prefix="  - ", continuation="    ")
        for cite in module.ug_citations
    )
    lines.append(f"- **SPARK 2014 Reference Manual**: <{ADACORE_SPARK_RM_URL}>")
    lines.extend(
        _wrap_md_line(cite, prefix="  - ", continuation="    ")
        for cite in module.rm_citations
    )
    lines.extend((
        f"- **ACAA ISO Ada 2022 + 2025 Amd. 1 (`http://` port 80 only)**: "
        f"<{ACAA_ADA22_AMD1_URL}> | <{ACAA_ADA22_LRM_TOC_URL}>",
        "",
    ))
    return "\n".join(lines)


def render_syntax_primer_markdown(module: CurriculumModule) -> str:
    """Render targeted C23/C++23/Python -> Ada 2022 & SPARK ``SYNTAX_PRIMER.md``.

    Args:
        module: Curriculum or custom exercise specification.

    Returns:
        Formatted ``SYNTAX_PRIMER.md`` contents (`<= 120` cols GFM).
    """
    lines: list[str] = [
        f"# Syntax & Proof Primer — `{module.slug}`",
        "",
        "Targeted delta guide for C23, C++23, and Python 3.15 systems engineers.",
        "",
        "## 1. Mental Model Delta Table",
        "",
        "| Concept | C23 / C++23 / Python View | Ada 2022 & SPARK Idiom | Static Guarantee |",
        "| :--- | :--- | :--- | :--- |",
    ]
    lines.extend(
        f"| **{row.concept}** | {row.c_cpp_python_view} | "
        f"{row.ada2022_spark_idiom} | {row.safety_guarantee} |"
        for row in module.syntax_rows
    )

    lines.extend([
        "",
        "## 2. Exercise-Specific Implementation Notes",
        "",
    ])
    lines.extend(
        _wrap_md_line(note, prefix="- ", continuation="  ")
        for note in module.primer_notes
    )

    lines.extend([
        "",
        "## 3. Anti-Spoiler & Proof Hygiene Rules",
        "",
        "- Keep `pragma Ada_2022;` and `SPARK_Mode => On` on all `.ads` specifications.",
        "- Never silence an unproved check with `pragma Annotate (GNATprove, False_Positive, ...)`.",
        "- Every loop mutating arrays or accumulators requires `pragma Loop_Invariant (...)`.",
        f"- Reference docs: <{ADACORE_SPARK_UG_URL}>, <{ADACORE_SPARK_RM_URL}>, and <{ACAA_ADA22_LRM_TOC_URL}>.",
        "",
    ])
    return "\n".join(lines)


def assemble_module_files(module: CurriculumModule) -> tuple[ExerciseFile, ...]:
    """Assemble the complete set of scaffolded files for ``module``.

    Args:
        module: Declarative ``CurriculumModule`` definition.

    Returns:
        Ordered tuple of ``ExerciseFile`` entries ready to write to disk.
    """
    base_files: list[ExerciseFile] = [
        ExerciseFile(
            relative_path="alire.toml",
            content=render_alire_toml(
                slug=module.slug,
                title=module.title,
                uses_sparklib=module.uses_sparklib,
            ),
        ),
        ExerciseFile(
            relative_path="SPEC.md",
            content=render_spec_markdown(module),
        ),
        ExerciseFile(
            relative_path="SYNTAX_PRIMER.md",
            content=render_syntax_primer_markdown(module),
        ),
        ExerciseFile(
            relative_path="gnat_practice.adc",
            content=render_gnat_practice_adc(),
        ),
        ExerciseFile(
            relative_path="practice.gpr",
            content=render_practice_gpr(
                ada_unit_names=module.ada_unit_names,
                uses_sparklib=module.uses_sparklib,
                standalone_library=module.track != "spark",
            ),
        ),
    ]
    if module.track == "spark":
        base_files.extend([
            ExerciseFile(
                relative_path="gnat_test.adc",
                content=render_gnat_test_adc(),
            ),
            ExerciseFile(
                relative_path="practice_tests.gpr",
                content=render_practice_tests_gpr(),
            ),
        ])
    base_files.extend(module.source_files)
    return tuple(base_files)


def _custom_spark_files(pkg_name: str, file_stem: str) -> tuple[ExerciseFile, ...]:
    """Build pure-SPARK custom kata Ada spec, anti-spoiler stub, and 4-tier AUnit tests.

    Returns:
        Tuple of pure-SPARK exercise and AUnit files.
    """
    ads = (
        "pragma Ada_2022;\n"
        "with Interfaces; use Interfaces;\n"
        "\n"
        f"package {pkg_name}\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "   Max_Watchdog_Age_Ns : constant Unsigned_64 := 5_000_000;\n"
        "   Max_Actuator_Cmd    : constant := 100.0;\n"
        "\n"
        "   subtype Command_Scalar is Float range -Max_Actuator_Cmd .. Max_Actuator_Cmd;\n"
        "   subtype Limit_Scalar is Float range 0.0 .. Max_Actuator_Cmd;\n"
        "\n"
        "   type Gate_State is (State_Armed, State_Fault_Latched);\n"
        "   type Gate_Status is\n"
        "     (Gate_Ok,\n"
        "      Gate_Err_Latched,\n"
        "      Gate_Err_Stale_Time,\n"
        "      Gate_Err_Limit_Exceeded,\n"
        "      Gate_Err_Unimplemented);\n"
        "\n"
        "   type Safety_Context is record\n"
        "      Limit : Limit_Scalar := 50.0;\n"
        "      State : Gate_State := State_Armed;\n"
        "   end record;\n"
        "\n"
        "   procedure Evaluate_Command\n"
        "     (Ctx       : in out Safety_Context;\n"
        "      Requested : Command_Scalar;\n"
        "      Cmd_Time  : Unsigned_64;\n"
        "      Now_Time  : Unsigned_64;\n"
        "      Safe_Cmd  : out Command_Scalar;\n"
        "      Status    : out Gate_Status)\n"
        "   with\n"
        "     Global => null,\n"
        "     Always_Terminates,\n"
        "     Post   =>\n"
        "       Ctx.Limit = Ctx'Old.Limit\n"
        "       and then Status /= Gate_Err_Unimplemented\n"
        "       and then (if Ctx'Old.State = State_Fault_Latched\n"
        "                 then\n"
        "                   Ctx.State = State_Fault_Latched\n"
        "                   and then Safe_Cmd = 0.0\n"
        "                   and then Status = Gate_Err_Latched\n"
        "                 elsif Now_Time < Cmd_Time or else Now_Time - Cmd_Time > Max_Watchdog_Age_Ns\n"
        "                 then\n"
        "                   Ctx.State = State_Fault_Latched\n"
        "                   and then Safe_Cmd = 0.0\n"
        "                   and then Status = Gate_Err_Stale_Time\n"
        "                 elsif abs (Requested) > Ctx.Limit\n"
        "                 then\n"
        "                   Ctx.State = State_Fault_Latched\n"
        "                   and then Safe_Cmd = 0.0\n"
        "                   and then Status = Gate_Err_Limit_Exceeded\n"
        "                 else\n"
        "                   Ctx.State = State_Armed and then Safe_Cmd = Requested and then Status = Gate_Ok);\n"
        f"end {pkg_name};\n"
    )
    adb = (
        "pragma Ada_2022;\n"
        "\n"
        f"package body {pkg_name}\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "\n"
        "   procedure Evaluate_Command\n"
        "     (Ctx       : in out Safety_Context;\n"
        "      Requested : Command_Scalar;\n"
        "      Cmd_Time  : Unsigned_64;\n"
        "      Now_Time  : Unsigned_64;\n"
        "      Safe_Cmd  : out Command_Scalar;\n"
        "      Status    : out Gate_Status)\n"
        "   is\n"
        "      pragma Unreferenced (Requested, Cmd_Time, Now_Time);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Replace sentinel outputs with Gold-proved logic.\n"
        "      Ctx.State := State_Armed;\n"
        "      Safe_Cmd := 0.0;\n"
        "      Status := Gate_Err_Unimplemented;\n"
        "   end Evaluate_Command;\n"
        "\n"
        f"end {pkg_name};\n"
    )
    test_pkg = f"Test_{pkg_name}"
    test_ads = (
        "pragma Ada_2022;\n"
        "with AUnit.Test_Cases;\n"
        "\n"
        f"package {test_pkg} is\n"
        "   type Test_Case is new AUnit.Test_Cases.Test_Case with null record;\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case);\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String;\n"
        "\n"
        "   procedure Test_Tier1_Nominal (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier2_Boundary (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier3_Fault_Latch (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        "   procedure Test_Tier4_Clock_Rewind (T : in out AUnit.Test_Cases.Test_Case'Class);\n"
        f"end {test_pkg};\n"
    )
    test_adb = (
        "pragma Ada_2022;\n"
        "with AUnit.Assertions;\n"
        f"with {pkg_name};\n"
        "use AUnit.Assertions;\n"
        f"use {pkg_name};\n"
        "\n"
        f"package body {test_pkg} is\n"
        "\n"
        "   overriding\n"
        "   procedure Register_Tests (T : in out Test_Case) is\n"
        "      use AUnit.Test_Cases.Registration;\n"
        "   begin\n"
        '      Register_Routine (T, Test_Tier1_Nominal\'Access, "Tier 1: Nominal pass-through");\n'
        '      Register_Routine (T, Test_Tier2_Boundary\'Access, "Tier 2: Exact boundary limits");\n'
        '      Register_Routine (T, Test_Tier3_Fault_Latch\'Access, "Tier 3: Monotonic fault latch");\n'
        '      Register_Routine (T, Test_Tier4_Clock_Rewind\'Access, "Tier 4: Clock rewind guard");\n'
        "   end Register_Tests;\n"
        "\n"
        "   overriding\n"
        "   function Name (T : Test_Case) return AUnit.Message_String is\n"
        "      pragma Unreferenced (T);\n"
        "   begin\n"
        f'      return AUnit.Format ("{{pkg_name[:40]}} 4-Tier Safety Suite");\n'
        "   end Name;\n"
        "\n"
        "   procedure Test_Tier1_Nominal (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Ctx    : Safety_Context := (Limit => 40.0, State => State_Armed);\n"
        "      Out_V  : Command_Scalar := -1.0;\n"
        "      Status : Gate_Status;\n"
        "   begin\n"
        "      Evaluate_Command (Ctx, 25.0, 1_000_000, 2_000_000, Out_V, Status);\n"
        '      Assert (Status = Gate_Ok, "Expected Gate_Ok for nominal command");\n'
        '      Assert (Out_V = 25.0, "Expected command pass-through");\n'
        "   end Test_Tier1_Nominal;\n"
        "\n"
        "   procedure Test_Tier2_Boundary (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Ctx    : Safety_Context := (Limit => 50.0, State => State_Armed);\n"
        "      Out_V  : Command_Scalar := 0.0;\n"
        "      Status : Gate_Status;\n"
        "   begin\n"
        "      Evaluate_Command (Ctx, -50.0, 1_000_000, 6_000_000, Out_V, Status);\n"
        '      Assert (Status = Gate_Ok, "Exact 5 ms and -Limit boundary must pass");\n'
        '      Assert (Out_V = -50.0, "Expected -50.0 boundary pass-through");\n'
        "   end Test_Tier2_Boundary;\n"
        "\n"
        "   procedure Test_Tier3_Fault_Latch (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Ctx    : Safety_Context := (Limit => 30.0, State => State_Armed);\n"
        "      Out_V  : Command_Scalar := 10.0;\n"
        "      Status : Gate_Status;\n"
        "   begin\n"
        "      Evaluate_Command (Ctx, 45.0, 1_000_000, 2_000_000, Out_V, Status);\n"
        '      Assert (Status = Gate_Err_Limit_Exceeded, "Expected limit violation");\n'
        '      Assert (Ctx.State = State_Fault_Latched, "Expected latched fault state");\n'
        "      Evaluate_Command (Ctx, 5.0, 2_500_000, 3_000_000, Out_V, Status);\n"
        '      Assert (Status = Gate_Err_Latched, "Latched gate must stay latched");\n'
        '      Assert (Out_V = 0.0, "Latched gate must output zero");\n'
        "   end Test_Tier3_Fault_Latch;\n"
        "\n"
        "   procedure Test_Tier4_Clock_Rewind (T : in out AUnit.Test_Cases.Test_Case'Class) is\n"
        "      pragma Unreferenced (T);\n"
        "      Ctx    : Safety_Context := (Limit => 30.0, State => State_Armed);\n"
        "      Out_V  : Command_Scalar := 10.0;\n"
        "      Status : Gate_Status;\n"
        "   begin\n"
        "      Evaluate_Command (Ctx, 10.0, 5_000_000, 4_999_999, Out_V, Status);\n"
        '      Assert (Status = Gate_Err_Stale_Time, "Clock rewind must fault");\n'
        '      Assert (Out_V = 0.0, "Clock rewind must force zero output");\n'
        "   end Test_Tier4_Clock_Rewind;\n"
        "\n"
        f"end {test_pkg};\n"
    )
    return (
        ExerciseFile(relative_path=f"src/{file_stem}.ads", content=ads),
        ExerciseFile(relative_path=f"src/{file_stem}.adb", content=adb),
        ExerciseFile(relative_path=f"tests/test_{file_stem}.ads", content=test_ads),
        ExerciseFile(relative_path=f"tests/test_{file_stem}.adb", content=test_adb),
        *render_aunit_runner_and_suite(test_pkg),
    )


def _custom_ffi_files(
    pkg_name: str,
    file_stem: str,
    track: TrackName,
) -> tuple[ExerciseFile, ...]:
    """Build custom FFI exercise files across spark-c23, spark-cpp23, spark-c23-cpp23.

    Returns:
        Tuple of SPARK, C23/C++23, GoogleTest, and CMake files.
    """
    ads = (
        "pragma Ada_2022;\n"
        "with Interfaces;   use Interfaces;\n"
        "with Interfaces.C; use Interfaces.C;\n"
        "\n"
        f"package {pkg_name}\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "   Max_Age_Ns : constant Unsigned_64 := 5_000_000;\n"
        "   subtype Bounded_Cmd is C_float range -100.0 .. 100.0;\n"
        "   subtype Limit_Cmd is C_float range 0.0 .. 100.0;\n"
        "\n"
        "   Gate_Ok                 : constant int := 0;\n"
        "   Gate_Err_Latched        : constant int := 1;\n"
        "   Gate_Err_Stale          : constant int := 2;\n"
        "   Gate_Err_Non_Finite     : constant int := 3;\n"
        "   Gate_Err_Limit_Exceeded : constant int := 4;\n"
        "   Gate_Err_Unimplemented  : constant int := -99;\n"
        "\n"
        "   type Raw_Cmd_Packet is record\n"
        "      Raw_Req  : C_float := 0.0;\n"
        "      Reserved : Unsigned_32 := 0;\n"
        "      Cmd_Ns   : Unsigned_64 := 0;\n"
        "   end record\n"
        "   with Convention => C, Size => 128, Alignment => 8;\n"
        "\n"
        "   for Raw_Cmd_Packet use\n"
        "     record\n"
        "       Raw_Req at 0 range 0 .. 31;\n"
        "       Reserved at 4 range 0 .. 31;\n"
        "       Cmd_Ns at 8 range 0 .. 63;\n"
        "     end record;\n"
        "\n"
        "   type Gate_Context is record\n"
        "      Max_Limit : Limit_Cmd := 50.0;\n"
        "      Latched   : Unsigned_32 := 0;\n"
        "   end record\n"
        "   with Convention => C, Size => 64, Alignment => 4;\n"
        "\n"
        "   for Gate_Context use\n"
        "     record\n"
        "       Max_Limit at 0 range 0 .. 31;\n"
        "       Latched at 4 range 0 .. 31;\n"
        "     end record;\n"
        "\n"
        "   procedure Evaluate_Verified\n"
        "     (Ctx      : in out Gate_Context;\n"
        "      Req      : Bounded_Cmd;\n"
        "      Cmd_Ns   : Unsigned_64;\n"
        "      Now_Ns   : Unsigned_64;\n"
        "      Safe_Out : out Bounded_Cmd;\n"
        "      Status   : out int)\n"
        "   with\n"
        "     Global => null,\n"
        "     Always_Terminates,\n"
        "     Post   =>\n"
        "       Ctx.Max_Limit = Ctx'Old.Max_Limit\n"
        "       and then Status /= Gate_Err_Unimplemented\n"
        "       and then (if Ctx'Old.Latched /= 0\n"
        "                 then Ctx.Latched /= 0 and then Safe_Out = 0.0 and then Status = Gate_Err_Latched\n"
        "                 elsif Now_Ns < Cmd_Ns or else Now_Ns - Cmd_Ns > Max_Age_Ns\n"
        "                 then Ctx.Latched = 1 and then Safe_Out = 0.0 and then Status = Gate_Err_Stale\n"
        "                 elsif abs (Req) > Ctx.Max_Limit\n"
        "                 then\n"
        "                   Ctx.Latched = 1 and then Safe_Out = 0.0 and then Status = Gate_Err_Limit_Exceeded\n"
        "                 else Ctx.Latched = 0 and then Safe_Out = Req and then Status = Gate_Ok);\n"
        "\n"
        "   procedure Spark_Custom_Gate_Eval\n"
        "     (Ctx      : in out Gate_Context;\n"
        "      Pkt      : Raw_Cmd_Packet;\n"
        "      Now_Ns   : Unsigned_64;\n"
        "      Safe_Out : out C_float;\n"
        "      Status   : out int)\n"
        "   with\n"
        "     Export              => True,\n"
        "     Convention          => C,\n"
        '     External_Name       => "spark_custom_gate_eval",\n'
        "     --  SAFETY: Zero-Trust C23 FFI boundary; Ctx and Pkt are validated\n"
        "     --  via 'Valid_Scalars before constrained subtype conversion.\n"
        "     Potentially_Invalid => (Ctx, Pkt),\n"
        "     Global              => null,\n"
        "     Always_Terminates;\n"
        f"end {pkg_name};\n"
    )
    adb = (
        "pragma Ada_2022;\n"
        "\n"
        f"package body {pkg_name}\n"
        "  with SPARK_Mode => On\n"
        "is\n"
        "\n"
        "   procedure Evaluate_Verified\n"
        "     (Ctx      : in out Gate_Context;\n"
        "      Req      : Bounded_Cmd;\n"
        "      Cmd_Ns   : Unsigned_64;\n"
        "      Now_Ns   : Unsigned_64;\n"
        "      Safe_Out : out Bounded_Cmd;\n"
        "      Status   : out int)\n"
        "   is\n"
        "      pragma Unreferenced (Req, Cmd_Ns, Now_Ns);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Implement Gold-proved envelope check.\n"
        "      Ctx.Latched := 0;\n"
        "      Safe_Out := 0.0;\n"
        "      Status := Gate_Err_Unimplemented;\n"
        "   end Evaluate_Verified;\n"
        "\n"
        "   procedure Spark_Custom_Gate_Eval\n"
        "     (Ctx      : in out Gate_Context;\n"
        "      Pkt      : Raw_Cmd_Packet;\n"
        "      Now_Ns   : Unsigned_64;\n"
        "      Safe_Out : out C_float;\n"
        "      Status   : out int)\n"
        "   is\n"
        "      pragma Unreferenced (Pkt, Now_Ns);\n"
        "   begin\n"
        "      --  RED-PHASE STUB: Check Ctx'Valid_Scalars, Pkt'Valid_Scalars, and\n"
        "      --  Pkt.Raw_Req in Bounded_Cmd, then delegate to Evaluate_Verified.\n"
        "      Ctx.Latched := 0;\n"
        "      Safe_Out := 0.0;\n"
        "      Status := Gate_Err_Unimplemented;\n"
        "   end Spark_Custom_Gate_Eval;\n"
        "\n"
        f"end {pkg_name};\n"
    )
    abi_h = (
        "#pragma once\n"
        "\n"
        "#include <stddef.h>\n"
        "#include <stdint.h>\n"
        "\n"
        "#ifdef __cplusplus\n"
        'extern "C" {\n'
        "#endif\n"
        "\n"
        "enum custom_gate_status : int32_t {\n"
        "  CUSTOM_GATE_OK = 0,\n"
        "  CUSTOM_GATE_ERR_LATCHED = 1,\n"
        "  CUSTOM_GATE_ERR_STALE = 2,\n"
        "  CUSTOM_GATE_ERR_NON_FINITE = 3,\n"
        "  CUSTOM_GATE_ERR_LIMIT = 4,\n"
        "  CUSTOM_GATE_ERR_NULL = 5,\n"
        "  CUSTOM_GATE_ERR_UNIMPLEMENTED = -99,\n"
        "};\n"
        "\n"
        "struct custom_raw_cmd_packet {\n"
        "  float raw_req;\n"
        "  uint32_t reserved;\n"
        "  uint64_t cmd_ns;\n"
        "};\n"
        "\n"
        "struct custom_gate_context {\n"
        "  float max_limit;\n"
        "  uint32_t latched;\n"
        "};\n"
        "\n"
        'static_assert(sizeof(struct custom_raw_cmd_packet) == 16U, "packet size");\n'
        'static_assert(offsetof(struct custom_raw_cmd_packet, cmd_ns) == 8U, "offset");\n'
        'static_assert(sizeof(struct custom_gate_context) == 8U, "ABI size mismatch");\n'
        'static_assert(offsetof(struct custom_gate_context, latched) == 4U, "offset");\n'
        "\n"
        "void spark_custom_gate_eval(struct custom_gate_context* ctx,\n"
        "                            const struct custom_raw_cmd_packet* pkt,\n"
        "                            uint64_t now_ns, float* safe_out,\n"
        "                            int32_t* status);\n"
        "\n"
        "#ifdef __cplusplus\n"
        '}  // extern "C"\n'
        "#endif\n"
    )
    c23_h = (
        "#pragma once\n"
        "\n"
        '#include "custom_gate_abi.h"\n'
        "\n"
        "#ifdef __cplusplus\n"
        'extern "C" {\n'
        "#endif\n"
        "\n"
        "[[nodiscard]] enum custom_gate_status c23_step_gate(\n"
        "    struct custom_gate_context* ctx, float raw_req, uint64_t cmd_ns,\n"
        "    uint64_t now_ns, float* safe_out);\n"
        "\n"
        "#ifdef __cplusplus\n"
        '}  // extern "C"\n'
        "#endif\n"
    )
    c23_c = (
        '#include "c23_custom_driver.h"\n'
        "\n"
        "#include <stdckdint.h>\n"
        "\n"
        "enum custom_gate_status c23_step_gate(\n"
        "    struct custom_gate_context* ctx, float raw_req, uint64_t cmd_ns,\n"
        "    uint64_t now_ns, float* safe_out) {\n"
        "  if (ctx == nullptr || safe_out == nullptr) {\n"
        "    return CUSTOM_GATE_ERR_NULL;\n"
        "  }\n"
        "  uint64_t age_ns = 0ULL;\n"
        "  (void)ckd_sub(&age_ns, now_ns, cmd_ns);\n"
        "  struct custom_raw_cmd_packet const pkt = {\n"
        "      .raw_req = raw_req,\n"
        "      .reserved = 0U,\n"
        "      .cmd_ns = cmd_ns,\n"
        "  };\n"
        "  int32_t raw_status = CUSTOM_GATE_ERR_UNIMPLEMENTED;\n"
        "  spark_custom_gate_eval(ctx, &pkt, now_ns, safe_out, &raw_status);\n"
        "  return (enum custom_gate_status)raw_status;\n"
        "}\n"
    )
    cpp_hpp = (
        "#pragma once\n"
        "\n"
        "#include <cstdint>\n"
        "#include <expected>\n"
        "\n"
        '#include "custom_gate_abi.h"\n'
        "\n"
        "namespace aegis::practice {\n"
        "\n"
        "class CustomGateFacade {\n"
        " public:\n"
        "  explicit CustomGateFacade(float max_limit) noexcept;\n"
        "  [[nodiscard]] std::expected<float, custom_gate_status> Step(\n"
        "      float raw_req, uint64_t cmd_ns, uint64_t now_ns) noexcept;\n"
        "  [[nodiscard]] bool IsLatched() const noexcept;\n"
        "\n"
        " private:\n"
        "  custom_gate_context ctx_{};\n"
        "};\n"
        "\n"
        "}  // namespace aegis::practice\n"
    )
    cpp_call_expr = (
        "c23_step_gate(&ctx_, raw_req, cmd_ns, now_ns, &safe_val)"
        if track == "spark-c23-cpp23"
        else (
            "([&]() noexcept {\n"
            "    custom_raw_cmd_packet const pkt{\n"
            "        .raw_req = raw_req, .reserved = 0U, .cmd_ns = cmd_ns};\n"
            "    int32_t st = CUSTOM_GATE_ERR_UNIMPLEMENTED;\n"
            "    spark_custom_gate_eval(&ctx_, &pkt, now_ns, &safe_val, &st);\n"
            "    return static_cast<custom_gate_status>(st);\n"
            "  })()"
        )
    )
    cpp_extra_inc = (
        '#include "c23_custom_driver.h"\n' if track == "spark-c23-cpp23" else ""
    )
    cpp_cpp = (
        '#include "cpp23_custom_facade.hpp"\n'
        f"{cpp_extra_inc}"
        "\n"
        "namespace aegis::practice {\n"
        "\n"
        "CustomGateFacade::CustomGateFacade(float max_limit) noexcept\n"
        "    : ctx_{.max_limit = max_limit, .latched = 0U} {}\n"
        "\n"
        "std::expected<float, custom_gate_status> CustomGateFacade::Step(\n"
        "    float raw_req, uint64_t cmd_ns, uint64_t now_ns) noexcept {\n"
        "  float safe_val = 0.0F;\n"
        f"  custom_gate_status const status = {cpp_call_expr};\n"
        "  if (status != CUSTOM_GATE_OK) {\n"
        "    return std::unexpected(status);\n"
        "  }\n"
        "  return safe_val;\n"
        "}\n"
        "\n"
        "bool CustomGateFacade::IsLatched() const noexcept {\n"
        "  return ctx_.latched != 0U;\n"
        "}\n"
        "\n"
        "}  // namespace aegis::practice\n"
    )

    files: list[ExerciseFile] = [
        ExerciseFile(relative_path=f"src/{file_stem}.ads", content=ads),
        ExerciseFile(relative_path=f"src/{file_stem}.adb", content=adb),
        ExerciseFile(relative_path="include/custom_gate_abi.h", content=abi_h),
    ]
    c23_srcs: list[str] = []
    cpp23_srcs: list[str] = []
    inc_dirs: list[str] = ["include"]

    if track in {"spark-c23", "spark-c23-cpp23"}:
        files.extend([
            ExerciseFile(relative_path="c_src/c23_custom_driver.h", content=c23_h),
            ExerciseFile(relative_path="c_src/c23_custom_driver.c", content=c23_c),
        ])
        c23_srcs.append("c_src/c23_custom_driver.c")
        inc_dirs.append("c_src")

    if track in {"spark-cpp23", "spark-c23-cpp23"}:
        files.extend([
            ExerciseFile(
                relative_path="cpp_src/cpp23_custom_facade.hpp",
                content=cpp_hpp,
            ),
            ExerciseFile(
                relative_path="cpp_src/cpp23_custom_facade.cpp",
                content=cpp_cpp,
            ),
        ])
        cpp23_srcs.append("cpp_src/cpp23_custom_facade.cpp")
        inc_dirs.append("cpp_src")

    if track == "spark-c23":
        gtest_cpp = (
            "#include <gtest/gtest.h>\n"
            "\n"
            "#include <cstdint>\n"
            "#include <limits>\n"
            "\n"
            '#include "c23_custom_driver.h"\n'
            "\n"
            "TEST(CustomSparkC23Suite, Tier1NominalPassThrough) {\n"
            "  custom_gate_context ctx{.max_limit = 50.0F, .latched = 0U};\n"
            "  float safe_out = -1.0F;\n"
            "  EXPECT_EQ(c23_step_gate(&ctx, 20.0F, 1'000'000ULL, 2'000'000ULL, &safe_out),\n"
            "            CUSTOM_GATE_OK);\n"
            "  EXPECT_FLOAT_EQ(safe_out, 20.0F);\n"
            "}\n"
            "\n"
            "TEST(CustomSparkC23Suite, Tier2BoundaryExactLimitAndDeadline) {\n"
            "  custom_gate_context ctx{.max_limit = 50.0F, .latched = 0U};\n"
            "  float safe_out = 0.0F;\n"
            "  EXPECT_EQ(c23_step_gate(&ctx, -50.0F, 1'000'000ULL, 6'000'000ULL, &safe_out),\n"
            "            CUSTOM_GATE_OK);\n"
            "  EXPECT_FLOAT_EQ(safe_out, -50.0F);\n"
            "}\n"
            "\n"
            "TEST(CustomSparkC23Suite, Tier3NanIngressLatchesFault) {\n"
            "  custom_gate_context ctx{.max_limit = 50.0F, .latched = 0U};\n"
            "  float safe_out = 9.0F;\n"
            "  float const nan_v = std::numeric_limits<float>::quiet_NaN();\n"
            "  EXPECT_EQ(c23_step_gate(&ctx, nan_v, 1'000'000ULL, 2'000'000ULL, &safe_out),\n"
            "            CUSTOM_GATE_ERR_NON_FINITE);\n"
            "  EXPECT_FLOAT_EQ(safe_out, 0.0F);\n"
            "  EXPECT_NE(ctx.latched, 0U);\n"
            "}\n"
            "\n"
            "TEST(CustomSparkC23Suite, Tier4NullPointerAndLatchPersistence) {\n"
            "  EXPECT_EQ(c23_step_gate(nullptr, 1.0F, 1ULL, 2ULL, nullptr),\n"
            "            CUSTOM_GATE_ERR_NULL);\n"
            "  custom_gate_context ctx{.max_limit = 25.0F, .latched = 0U};\n"
            "  float safe_out = 5.0F;\n"
            "  EXPECT_EQ(c23_step_gate(&ctx, 40.0F, 1'000ULL, 2'000ULL, &safe_out),\n"
            "            CUSTOM_GATE_ERR_LIMIT);\n"
            "  EXPECT_EQ(c23_step_gate(&ctx, 5.0F, 2'500ULL, 3'000ULL, &safe_out),\n"
            "            CUSTOM_GATE_ERR_LATCHED);\n"
            "}\n"
        )
    else:
        gtest_cpp = (
            "#include <gtest/gtest.h>\n"
            "\n"
            "#include <limits>\n"
            "\n"
            '#include "cpp23_custom_facade.hpp"\n'
            "\n"
            "using aegis::practice::CustomGateFacade;\n"
            "\n"
            "TEST(CustomSparkCpp23Suite, Tier1NominalExpectedValue) {\n"
            "  CustomGateFacade gate(50.0F);\n"
            "  auto const res = gate.Step(22.5F, 1'000'000ULL, 2'000'000ULL);\n"
            "  ASSERT_TRUE(res.has_value());\n"
            "  EXPECT_FLOAT_EQ(*res, 22.5F);\n"
            "  EXPECT_FALSE(gate.IsLatched());\n"
            "}\n"
            "\n"
            "TEST(CustomSparkCpp23Suite, Tier2ExactBoundaryPassThrough) {\n"
            "  CustomGateFacade gate(50.0F);\n"
            "  auto const res = gate.Step(-50.0F, 1'000'000ULL, 6'000'000ULL);\n"
            "  ASSERT_TRUE(res.has_value());\n"
            "  EXPECT_FLOAT_EQ(*res, -50.0F);\n"
            "}\n"
            "\n"
            "TEST(CustomSparkCpp23Suite, Tier3NanIngressRejectedViaExpectedError) {\n"
            "  CustomGateFacade gate(50.0F);\n"
            "  float const nan_v = std::numeric_limits<float>::quiet_NaN();\n"
            "  auto const res = gate.Step(nan_v, 1'000'000ULL, 2'000'000ULL);\n"
            "  ASSERT_FALSE(res.has_value());\n"
            "  EXPECT_EQ(res.error(), CUSTOM_GATE_ERR_NON_FINITE);\n"
            "  EXPECT_TRUE(gate.IsLatched());\n"
            "}\n"
            "\n"
            "TEST(CustomSparkCpp23Suite, Tier4LatchPersistenceAcrossValidFollowUp) {\n"
            "  CustomGateFacade gate(30.0F);\n"
            "  auto const bad = gate.Step(45.0F, 1'000ULL, 2'000ULL);\n"
            "  ASSERT_FALSE(bad.has_value());\n"
            "  EXPECT_EQ(bad.error(), CUSTOM_GATE_ERR_LIMIT);\n"
            "  auto const after = gate.Step(5.0F, 2'500ULL, 3'000ULL);\n"
            "  ASSERT_FALSE(after.has_value());\n"
            "  EXPECT_EQ(after.error(), CUSTOM_GATE_ERR_LATCHED);\n"
            "}\n"
        )

    files.extend([
        ExerciseFile(relative_path="tests/test_custom_gate.cpp", content=gtest_cpp),
        ExerciseFile(
            relative_path="CMakeLists.txt",
            content=render_polyglot_cmake(
                project_name=f"Practice_{pkg_name.replace('_', '')}",
                c23_sources=c23_srcs,
                cpp23_sources=cpp23_srcs,
                gtest_sources=["tests/test_custom_gate.cpp"],
                include_dirs=inc_dirs,
            ),
        ),
    ])
    return tuple(files)


def build_custom_module(
    *,
    slug: str,
    track: TrackName,
    title: str | None = None,
    prefix: str | None = None,
) -> CurriculumModule:
    """Construct a complete custom ``CurriculumModule`` for ``scaffold-custom``.

    Args:
        slug: Raw or normalized exercise slug.
        track: Selected track (``spark``, ``spark-c23``, ``spark-cpp23``, ``spark-c23-cpp23``).
        title: Optional human-readable title override.
        prefix: Optional uppercase requirement ID prefix override.

    Returns:
        Ready-to-scaffold ``CurriculumModule`` with anti-spoiler stubs and 4-tier tests.
    """
    norm_slug = normalize_slug(slug)
    pkg_name = derive_ada_package_name(norm_slug)
    file_stem = pkg_name.lower()
    resolved_prefix = derive_prefix(norm_slug, prefix)
    resolved_title = (
        title.strip() if title and title.strip() else pkg_name.replace("_", " ")
    )

    source_files = (
        _custom_spark_files(pkg_name, file_stem)
        if track == "spark"
        else _custom_ffi_files(pkg_name, file_stem, track)
    )

    return CurriculumModule(
        module_id="CUSTOM",
        order=99,
        slug=norm_slug,
        title=resolved_title,
        track=track,
        prefix=resolved_prefix,
        assurance_tier="Gold",
        ada_unit_names=(pkg_name,),
        uses_sparklib=False,
        scenario_summary=(
            f"Custom OS-agnostic physical robotics / autonomous vehicle safety gate "
            f"(`{pkg_name}`) on track `{track}`, enforcing fresh monotonic timestamps, "
            f"finite bounded actuation limits, and fail-safe zero-output fault latching."
        ),
        spark_focus=(
            "Ada 2022 constrained scalar subtypes, Silver AoRTE, Gold functional "
            "postconditions, and zero-copy C23/C++23 FFI `'Valid` ingress defense."
        ),
        common_trap=(
            "Forgetting to check `'Valid` on raw C floats before converting to a "
            "constrained SPARK `Float range` subtype, or allowing a latched fault "
            "state to self-clear on subsequent nominal inputs."
        ),
        ug_citations=(
            "Sec. 8.1 Software Assurance with SPARK (Stone 8.1.2 .. Gold 8.1.5): "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/usage_scenarios.html#software-assurance-with-spark",
            "Sec. 5.1.3 Data Validity & Sec. 5.5.5 Aspect Potentially_Invalid: "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/source/specification_features.html#aspect-potentially-invalid",
            "Sec. 5.2 Subprogram Contracts (`Pre`, `Post`, `Contract_Cases`, `Global`, `Depends`): "
            "https://docs.adacore.com/spark2014-docs/html/ug/en/source/subprogram_contracts.html",
        ),
        rm_citations=(
            "SPARK RM Ch. 6 Subprograms (`6.1` Contracts): "
            "https://docs.adacore.com/spark2014-docs/html/lrm/subprograms.html",
            "SPARK RM Sec. 13.9.1 Data Validity (`'Valid`, `'Valid_Scalars`, `Potentially_Invalid`): "
            "https://docs.adacore.com/spark2014-docs/html/lrm/representation-issues.html#data-validity",
            "SPARK RM Sec. 14.20 & ACAA LRM Annex B (`Convention => C`, port-80 `http://`): "
            "http://www.ada-auth.org/standards/22rm_w_amd1/html/RM-B-3.html",
        ),
        requirements=(
            RequirementItem(
                req_id=f"{resolved_prefix}-REQ-001",
                summary="Pass nominal fresh commands within `[-Limit .. Limit]` unchanged.",
                verification="Gold `Post` + Tier 1 & Tier 2 runtime tests",
            ),
            RequirementItem(
                req_id=f"{resolved_prefix}-REQ-002",
                summary="Reject clock rewind (`Now < Cmd`) and stale age (`> 5 ms`) with zero output.",
                verification="Silver AoRTE + Gold `Post` + Tier 2 & Tier 4 tests",
            ),
            RequirementItem(
                req_id=f"{resolved_prefix}-REQ-003",
                summary="Latch `Fault` permanently and force `0.0` output on limit or `NaN`/`Inf` violation.",
                verification="Gold `Post` + `'Valid` ingress + Tier 3 & Tier 4 tests",
            ),
            RequirementItem(
                req_id=f"{resolved_prefix}-REQ-004",
                summary="Eliminate all `Unimplemented` stub paths with zero unproved VCs.",
                verification="`gnatprove --level=4 --warnings=error`",
            ),
        ),
        syntax_rows=(
            SyntaxDeltaRow(
                concept="Assignment vs Equality",
                c_cpp_python_view="`x = y;` / `x == y` / `x != y`",
                ada2022_spark_idiom="`X := Y;` / `X = Y` / `X /= Y`",
                safety_guarantee="Assignment inside boolean conditions is a syntax error.",
            ),
            SyntaxDeltaRow(
                concept="Finite Float Subtypes",
                c_cpp_python_view="`float` allows `NaN`/`±Inf`; requires `std::isfinite(x)`",
                ada2022_spark_idiom="`subtype Cmd is Float range -100.0 .. 100.0;` + `X'Valid`",
                safety_guarantee="`gnatprove` proves `NaN`/`±Inf` can never exist in `Cmd`.",
            ),
            SyntaxDeltaRow(
                concept="Parameter Modes",
                c_cpp_python_view="`const T*`, `T* out`, `T& inout`",
                ada2022_spark_idiom="`in`, `out`, `in out` modes (no hidden aliasing)",
                safety_guarantee="Flow analysis proves complete initialization of `out` params.",
            ),
        ),
        primer_notes=(
            f"Edit `src/{file_stem}.adb` (and customize `SPEC.md` / `src/{file_stem}.ads` if tailoring API contracts).",
            "Use `and then` / `or else` short-circuit boolean operators in guards and contracts.",
            "On FFI boundaries (`Convention => C`), check `Raw_Req'Valid` before converting to `Bounded_Cmd`.",
        ),
        source_files=source_files,
    )
