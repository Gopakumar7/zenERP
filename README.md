# zenERP - Enterprise Resource Planning for Sama'a Plastic

Welcome to the **Sama'a Plastic ERP (zenERP)** system. This guide provides an overview of how to use the system effectively.

## Quick Start
1. **Accessing the System**: Navigate to the root URL and log in using your credentials.
2. **Dashboard Overview**: Once logged in, you will be taken to the **Distribution Overview** dashboard. This shows real-time KPIs like Total Revenue, Gross Profit, and Order Volume.
3. **App Launcher**: Use the portal home page to quickly jump between modules like Sales, Purchase, Inventory, and Accounting.

## Core Modules

### 📦 Inventory
- **Checking Stock**: Go to Inventory > Products and search for an item. The "Quantity On Hand" field shows current levels.
- **Reordering Rules**: Set minimum and maximum stock levels in Inventory > Reordering Rules to automate purchase requests.

### 💰 Sales
- **Creating Orders**: Navigate to the Sales module, click "Create", and follow the prompts to add a customer and products.
- **Confirming Quotations**: Once a quotation is ready, click "Confirm" to convert it into a Sales Order and trigger stock deduction.

### 🛍️ Purchase
- **Purchase Requests**: Create requests for new materials in the Purchase module. Once approved, they can be converted to Purchase Orders.
- **Goods Receipt**: When items arrive, confirm the Goods Receipt to update stock levels.

## Advanced & New Features

### ⚙️ Dynamic Module Management
You can enable or disable entire features (like AI or Van Sales) by editing the `src/modules_config.txt` file. Use the format `module_name: Y` (Active) or `module_name: N` (Inactive).

### 💳 Payment Registration
For any confirmed Sales or Purchase Order, you can now quickly register a payment using the **Register Payment** button. This automatically reconciles the financial entries and marks the order as Paid.

### 📊 Advanced Analytics
The Dashboard now includes a **Product Performance: Margin vs. Profit** chart. This allows you to identify your best-performing products by comparing percentage margins with absolute profit values.

### 📅 Dashboard Timeframes
Use the dropdown in the top right of the Dashboard to filter all metrics and charts by specific dates (e.g., Today, Last Month, YTD, or a Custom Range).

## 🤖 AI Assistant
If you have any questions while using the system, click the **Chatbot icon** in the bottom right corner of the Portal. Our ERP Assistant is trained to answer "How-To" questions about every module.

---
*For technical support, contact the IT department.*
