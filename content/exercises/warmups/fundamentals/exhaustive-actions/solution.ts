type Action = { type: "add"; sku: string } | { type: "remove"; sku: string } | { type: "clear" }

export function apply(cart: string[], action: Action): string[] {
  switch (action.type) {
    case "add":
      return [...cart, action.sku]
    case "remove":
      return cart.filter((sku) => sku !== action.sku)
    case "clear":
      return []
    default: {
      const unknown: never = action
      throw new Error(`unknown action: ${JSON.stringify(unknown)}`)
    }
  }
}
