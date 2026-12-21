type Line = { sku: string; qty: number }

export function totalQty(lines: Line[]): number {
  return lines.reduce((sum, line) => sum + line.qty, 0)
}
