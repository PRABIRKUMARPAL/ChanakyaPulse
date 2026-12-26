interface StockCardProps {
  symbol: string
  name: string
  price: number
  change: number
  changePercent: number
}

export default function StockCard({ symbol, name, price, change, changePercent }: StockCardProps) {
  const isPositive = change >= 0
  
  return (
    <div className="bg-white p-4 rounded-lg shadow-md border">
      <div className="flex justify-between items-start mb-2">
        <div>
          <h3 className="font-bold text-lg">{symbol}</h3>
          <p className="text-gray-600 text-sm">{name}</p>
        </div>
        <span className={`px-2 py-1 rounded text-xs font-medium ${
          isPositive ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'
        }`}>
          {isPositive ? '↑' : '↓'} {Math.abs(changePercent).toFixed(2)}%
        </span>
      </div>
      
      <div className="flex justify-between items-center">
        <span className="text-2xl font-bold">${price.toFixed(2)}</span>
        <span className={`text-sm ${isPositive ? 'text-green-600' : 'text-red-600'}`}>
          {isPositive ? '+' : ''}{change.toFixed(2)}
        </span>
      </div>
    </div>
  )
}