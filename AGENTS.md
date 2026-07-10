# Project Instructions

## UI Component Rule

This project is a quantitative trading platform. When changing or adding UI:

- Prefer Ant Design (`antd`) components for standard product UI: buttons, forms, inputs, selects, segmented controls, tabs, tables, cards, stats, alerts, badges, tags, drawers, modals, menus, layout primitives, and empty/loading states.
- Do not hand-roll basic UI components when an Ant Design component exists.
- Keep custom CSS focused on page layout, chart rendering, brand tokens, and small product-specific composition details.
- Custom visualizations such as equity curves, drawdown charts, and trading-specific graphics may remain custom when Ant Design does not provide the needed domain behavior.
- Use Ant Design theming through `ConfigProvider` so light/dark mode and component styling stay consistent.
