# Reddit Search & Keyword Monitor Scraper

[![Run on Apify](https://img.shields.io/badge/Run%20on-Apify%20Cloud-00C853?style=for-the-badge)](https://apify.com/extensive_rubble/apify-reddit-search-monitor)

Extract fresh Reddit posts, discussions, upvotes, and top comments by **keyword** or **subreddit** in seconds — **no Reddit login, cookies, or OAuth API key required**. Outputs structured JSON, CSV, Excel, and clean **AI/RAG-ready Markdown**.

## Key Business Use Cases

- **Real-Time Brand & Competitor Monitoring**: Schedule hourly or daily runs to track every mention of your brand, competitors, or niche keywords across Reddit.
- **B2B SaaS Lead Generation**: Discover high-intent buyers actively asking for software recommendations or complaining about incumbents in `r/SaaS`, `r/entrepreneur`, `r/startups`, and industry subreddits.
- **AI Agents, RAG & Sentiment Analysis**: Every post includes a pre-formatted `markdown` field ready for LangChain, LlamaIndex, Pinecone, OpenAI, Claude, or **Apify MCP Server** agents.

## How to Scrape Reddit Without an API Key

1. Enter one or more keywords in **Search Keywords** (e.g., `["AI agent", "CRM alternative"]`).
2. Optionally specify **Subreddits** (e.g., `["SaaS", "marketing"]`) to focus on high-signal communities.
3. Choose **Sort Order** (`new`, `relevance`, `hot`, `top`, `comments`) and **Time Range** (`hour`, `day`, `week`, `month`, `year`, `all`).
4. Click **Start** — download clean JSON/CSV or connect directly to **n8n, Make, or Zapier**.

## Sample Output (JSON)

```json
{
  "id": "1h8abc2",
  "title": "What is the best AI agent workflow for lead generation?",
  "selftext": "We are evaluating tools to monitor Reddit mentions automatically...",
  "author": "saas_founder",
  "subreddit": "SaaS",
  "score": 42,
  "upvoteRatio": 0.94,
  "numComments": 18,
  "createdUtc": 1733120400,
  "createdIso": "2026-12-02T09:00:00+00:00",
  "url": "https://www.reddit.com/r/SaaS/comments/1h8abc2/...",
  "permalink": "https://www.reddit.com/r/SaaS/comments/1h8abc2/...",
  "flair": "Question",
  "isNsfw": false,
  "isVideo": false,
  "matchedQuery": "r/SaaS | AI agent",
  "comments": [],
  "markdown": "# What is the best AI agent workflow for lead generation?\n- **Subreddit:** r/SaaS ..."
}
```

## API Usage (Python & Node.js)

### Python
```python
from apify_client import ApifyClient

client = ApifyClient("YOUR_APIFY_TOKEN")
run = client.actor("extensive_rubble/apify-reddit-search-monitor").call(run_input={
    "queries": ["AI agent"],
    "subreddits": ["SaaS"],
    "sort": "new",
    "timeFilter": "week",
    "maxItems": 50,
})
for item in client.dataset(run["defaultDatasetId"]).iterate_items():
    print(item["subreddit"], item["title"], item["permalink"])
```

### Node.js
```javascript
import { ApifyClient } from 'apify-client';

const client = new ApifyClient({ token: 'YOUR_APIFY_TOKEN' });
const run = await client.actor('extensive_rubble/apify-reddit-search-monitor').call({
    queries: ['AI agent'],
    subreddits: ['SaaS'],
    maxItems: 50,
});
const { items } = await client.dataset(run.defaultDatasetId).listItems();
console.log(items);
```

## Pricing

Simple **Pay-Per-Event** pricing at **$2.00 per 1,000 Reddit posts** (`$0.002 / post`). No monthly rental fee — pay only for actual posts extracted.

## FAQ

**Do I need a Reddit account or API key?**
No. This Actor extracts publicly available Reddit discussions without login or OAuth credentials.

**Can I connect this to n8n, Make, or AI Agents (MCP)?**
Yes. Use the official Apify integration in n8n/Make/Zapier or connect via the Apify MCP Server so AI agents can search Reddit on demand.

**How does it handle Reddit rate limits?**
It uses lightweight HTTP requests with Apify Proxy support and an automatic public-archive fallback for subreddit monitoring to maintain high reliability.
