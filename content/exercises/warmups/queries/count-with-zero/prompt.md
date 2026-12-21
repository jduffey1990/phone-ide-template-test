List every customer with how many orders they placed, by name.

Customers who never ordered must still show up, with `0`.

| name | orders |
| --- | --- |
| Ada | 2 |
| Dana | 0 |
| ... | ... |

The join is already written: add the count.

Tables:

- `customers(id, name)`
- `orders(id, customer_id, total_cents)`
