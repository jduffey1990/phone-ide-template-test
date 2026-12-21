A `LEFT JOIN` keeps every customer.
When a customer has no orders, the join still produces one row for them, with every `o.` column set to `NULL`.

`COUNT(*)` counts rows, so Dana's single all-`NULL` row counts as `1`.
`COUNT(o.id)` counts only rows where `o.id` is not `NULL`, so Dana gets `0`.

Rule of thumb: after a `LEFT JOIN`, count a column from the right-hand table, usually its primary key.
