export const COMPANIES = ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'META']
export const ALL_COMPANIES = 'ALL'
export const NAMES = { AAPL: 'Apple', MSFT: 'Microsoft', GOOGL: 'Alphabet', AMZN: 'Amazon', META: 'Meta' }
export const HISTORY_KEY = 'fsight_history'
export const HISTORY_LIMIT = 20

// The first question of each pair brings up the key figures.
export const TICKER_EXAMPLES = {
  ALL: [
    'How much did Amazon, Microsoft and Alphabet make from cloud services (AWS, Microsoft Cloud, Google Cloud) in their latest year?',
    'How do these companies describe artificial intelligence as a risk?',
  ],
  AAPL: [
    "What were Apple's total net sales, net income and Services net sales in the latest fiscal year?",
    'What risks does Apple describe around tariffs and its supply chain?',
  ],
  MSFT: [
    "What were Microsoft's total revenue, operating income and net income in the latest fiscal year?",
    'What risks does Microsoft see in its AI investments?',
  ],
  GOOGL: [
    'How much revenue did Google Search, YouTube ads and Google Cloud generate in the latest year?',
    'What antitrust cases does Alphabet disclose?',
  ],
  AMZN: [
    'What were AWS net sales and operating income in the latest year?',
    'How does Amazon describe its competition?',
  ],
  META: [
    "What were Meta's revenue, net income and Reality Labs operating loss in the latest year?",
    'What regulatory risks does Meta face in the European Union?',
  ],
}
