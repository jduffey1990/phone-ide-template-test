Each node owns one pointer, `next`.
Reversing means making every `next` point at the node before it instead of the node after it.

The loop walks forward with a current node, carrying a second reference to the already-reversed part behind it.
At each step, pointing the current node's `next` at the reversed part flips one link, but that overwrites the only reference to the rest of the list, so the following node has to be saved first.
Then both references step forward: the reversed part now starts at the current node, and the current node becomes the saved one.
When the current node runs off the end, the reversed part starts at the old tail, which is the new head.

O(n) time, O(1) extra space, and every node object is reused.

A recursive version reads nicely but uses one stack frame per node, so its depth grows with the list.

Rule of thumb: in pointer surgery, save what you are about to overwrite, then rewire, then advance.
