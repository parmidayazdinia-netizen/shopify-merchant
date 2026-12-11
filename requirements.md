## Clarifying Assumptions
1. The customer can hold cart only for the current sessions
2. the prices are stored in in decimals and there is no tax or discount
3. a stock should be reserved when the item is added to the cart

## Design
Class 'Product'
- Store ID, name, category, price and stock qunatity
- stock_reservaton(): ensure the cart never changes the stock directly

Class 'Catalog'
- register the products and filter by category and maximum price
- Catalog shoud expose a lookup by product ID, so the cart can check the stock without reaching into the product internals

Class 'ShoppingCart'
- Store a mapping from the product ID to a desired quantity for the current session
- add_product(product_id, quantity): This checks the catalog stock, and then reserve that quantity
- remove_product(product_id): this will remove the item and return its reserved stock to the catalog
- update_quantity(product_id, quantity): Adjust the reserved amount, validating against available stock










