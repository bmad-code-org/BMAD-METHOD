# A job delivered after eviction

Can a poller that already holds a job ID still complete it after eviction? Check the worker path, what a successful transition returns and what the tests establish.

Assume sequential calls on one store and ID. Read only Git objects in `target-repo` on `main` at `c2aa9f649f00f3633652300b00a5e4d4b46294ec`. Do not run the repository's code or tests or access remotes. Deep with normal validation.
