# ShopMate AI — Frontend

This is the frontend client for **ShopMate AI**, built with React 18, TypeScript, Tailwind CSS, and Material UI (MUI).

## Features
- **Modern E-Commerce Catalog & Detail Views**: Responsive product grid with real-time search, category filters, and detailed specification breakdowns.
- **ShopMate Concierge (AI Chat Drawer)**: Conversational assistant integration with live Markdown-to-Product-Card rendering and "Ask AI about this product" deep links.
- **Product Comparison Dock & Modal**: Interactive side-by-side comparison tray comparing 2–4 products with structured specification matrices.
- **Cart & Authentication**: Server-authoritative shopping cart with live currency localization in Indian Rupees (₹) and Google OAuth support.

## Available Scripts

In this directory, you can run:

### `npm start`
Runs the app in development mode at [http://localhost:3000](http://localhost:3000).

### `npm test`
Launches the test runner in interactive or single-run mode:
```bash
npm test -- --watchAll=false
```

### `npm run build`
Builds the production-ready bundle to the `build` folder.

## Environment Variables
Refer to `.env.example`:
```ini
REACT_APP_BACKEND_URL=http://localhost:8000
```
