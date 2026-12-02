// Package twosum solves LeetCode #1 (Two Sum) in single-pass linear time.
//
// URL: https://leetcode.com/problems/two-sum/
// Difficulty: Easy
// Time complexity: O(n) average using a pre-sized value-to-index map.
// Space complexity: O(n) auxiliary storage.
package twosum

// TwoSum finds two distinct indices i < j in nums such that nums[i]+nums[j] == target.
// It returns ([2]int{}, false) when len(nums) < 2 or no matching pair exists.
func TwoSum(nums []int, target int) ([2]int, bool) {
	if len(nums) < 2 {
		return [2]int{}, false
	}

	seen := make(map[int]int, len(nums))
	for i, num := range nums {
		if prevIdx, ok := seen[target-num]; ok {
			return [2]int{prevIdx, i}, true
		}
		seen[num] = i
	}
	return [2]int{}, false
}

// twoSum implements the official LeetCode #1 Go function signature by
// delegating to TwoSum.
func twoSum(nums []int, target int) []int {
	pair, ok := TwoSum(nums, target)
	if !ok {
		return nil
	}
	return []int{pair[0], pair[1]}
}
