# Reddit Search & Keyword Monitor Scraper

Extract fresh Reddit posts, discussions, upvotes, and top comments by **keyword** or **subreddit** in seconds — no Reddit login or API key required, with clean **AI/RAG-ready Markdown & JSON output**.

## Why use this Reddit Search Scraper?

- **Brand & Keyword Monitoring**: Track mentions of your brand, competitors, or product category across Reddit on a schedule (n8n, Make, Zapier, or Apify Schedules).
- **B2B Lead & Pain-Point Discovery**: Find users actively asking for software recommendations or complaining about competitors in target subreddits (`r/SaaS`, `r/entrepreneur`, `r/startups`, etc.).
- **AI & RAG Market Sentiment**: Every post includes a clean `markdown` field ready to feed directly into LLMs, vector databases, or MCP AI agents.
- **Fast, Lightweight & Resilient**: Pure HTTP architecture (no slow headless browser), with automatic proxy support and fallback archiving so your runs stay fast and reliable.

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

## Pricing

Simple **Pay-Per-Event** pricing — you only pay for the Reddit posts actually extracted (no monthly rental fees). Lightweight HTTP execution keeps your compute usage minimal.

## Input Parameters

| Field | Type | Description |
| :--- | :--- | :--- |
| `queries` | `string[]` | Keywords or phrases to search (e.g., `["AI agent", "web scraping"]`). |
| `subreddits` | `string[]` | Optional subreddits (without `r/`) to scope your search or monitor directly. |
| `sort` | `string` | `new`, `relevance`, `hot`, `top`, or `comments`. |
| `timeFilter` | `string` | `hour`, `day`, `week`, `month`, `year`, or `all`. |
| `maxItems` | `integer` | Maximum unique posts to return (default `25`, up to `5,000`). |
| `includeComments` | `boolean` | Attach top comments to each post (default `false`). |
| `proxyConfiguration` | `object` | Recommended: Apify Residential Proxy for global Reddit search. |

## Integrations

Connect directly via **Apify API**, **MCP Server** for AI agents, **n8n**, **Make**, **Zapier**, or export to **JSON / CSV / Excel / Google Sheets**.
