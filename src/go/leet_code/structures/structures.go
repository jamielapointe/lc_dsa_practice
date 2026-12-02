// Package structures provides canonical singly linked list and binary tree
// node definitions and conversion helpers shared across Go LeetCode solutions.
package structures

// ListNode represents a node in a singly linked list compatible with LeetCode.
type ListNode struct {
	Val  int
	Next *ListNode
}

// BuildList constructs a singly linked list from vals in order, returning nil
// when vals is empty.
func BuildList(vals []int) *ListNode {
	if len(vals) == 0 {
		return nil
	}
	var sentinel ListNode
	tail := &sentinel
	for _, v := range vals {
		tail.Next = &ListNode{Val: v}
		tail = tail.Next
	}
	return sentinel.Next
}

// ListToSlice collects node values from head to tail into a slice, returning
// nil when head is nil.
func ListToSlice(head *ListNode) []int {
	if head == nil {
		return nil
	}
	var out []int
	for cur := head; cur != nil; cur = cur.Next {
		out = append(out, cur.Val)
	}
	return out
}

// TreeNode represents a node in a binary tree compatible with LeetCode.
type TreeNode struct {
	Val   int
	Left  *TreeNode
	Right *TreeNode
}

// BuildTree constructs a binary tree from LeetCode compact level-order
// notation, where nil entries denote absent child nodes without consuming
// grandchild slots. Callers can pass inline pointers via Go 1.26+ new(expr),
// such as []*int{new(1), nil, new(2), new(3)}.
func BuildTree(levelOrder []*int) *TreeNode {
	if len(levelOrder) == 0 || levelOrder[0] == nil {
		return nil
	}

	root := &TreeNode{Val: *levelOrder[0]}
	queue := make([]*TreeNode, 0, len(levelOrder))
	queue = append(queue, root)
	head := 0
	idx := 1

	for head < len(queue) && idx < len(levelOrder) {
		parent := queue[head]
		queue[head] = nil
		head++

		if levelOrder[idx] != nil {
			parent.Left = &TreeNode{Val: *levelOrder[idx]}
			queue = append(queue, parent.Left)
		}
		idx++

		if idx < len(levelOrder) {
			if levelOrder[idx] != nil {
				parent.Right = &TreeNode{Val: *levelOrder[idx]}
				queue = append(queue, parent.Right)
			}
			idx++
		}
	}

	return root
}

// TreeToLevelOrder serializes root into LeetCode compact level-order notation
// with trailing nil entries trimmed, returning nil when root is nil.
func TreeToLevelOrder(root *TreeNode) []*int {
	if root == nil {
		return nil
	}

	var out []*int
	queue := []*TreeNode{root}
	head := 0

	for head < len(queue) {
		node := queue[head]
		queue[head] = nil
		head++

		if node == nil {
			out = append(out, nil)
			continue
		}
		out = append(out, new(node.Val))
		queue = append(queue, node.Left, node.Right)
	}

	for len(out) > 0 && out[len(out)-1] == nil {
		out = out[:len(out)-1]
	}
	return out
}
