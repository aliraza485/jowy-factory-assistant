# Jowy — Arabic WhatsApp AI Assistant for Garment Factories

Jowy is an Egyptian Arabic AI operations assistant built for garment and denim factories. It allows factory owners and managers to check inventory, track customer balances, and record sales directly through natural WhatsApp-style conversations backed by OpenAI function/tool calling and SQLite.

## Key Features

- **Natural Egyptian Arabic & MSA Understanding:** Recognizes colloquial Egyptian factory phrasing (e.g., `كام فاضل من موديل 5؟`, `بعت 20 بنطلون جينز موديل 1 لأحمد`).
- **Ambiguity Resolution (Zero Guessing):** Asks targeted follow-up questions when the model, variant, or quantity is missing instead of assuming from prior context.
- **Mandatory Pre-Save Confirmation:** Displays a clear transaction summary (customer, model, quantity, total in EGP, and payment status) and requires explicit user confirmation before writing to the database.
- **Real-Time Inventory & Reorder Alerts:** Updates SQLite stock levels immediately upon confirmation and alerts the user when stock reaches or drops below the reorder threshold.
- **Cash & Deferred Payment Tracking:** Supports both immediate (`مدفوع`) and deferred/credit (`آجل - غير مدفوع`) sales.

## Tech Stack

- **Backend:** Python, FastAPI, Uvicorn
- **AI / Tool Calling:** OpenAI API (`gpt-4o-mini`)
- **Database:** SQLite (`jowy_factory.db`)
- **Frontend:** Local WhatsApp Web simulator UI (`index.html`)

## Project Structure

- `main.py` — FastAPI server and chat API endpoint
- `agent.py` — System prompt, conversation memory, and OpenAI tool-calling loop
- `tools.py` — SQLite database tools (`get_inventory`, `record_sale`, `get_customer_balance`, etc.)
- `init_db.py` — Database schema creation and sample factory inventory seeding
- `index.html` — WhatsApp-style web chat interface
- `requirements.txt` — Python dependencies

## How to Run Locally

1. **Clone the repository and navigate into the project folder:**
   ```bash
   git clone [https://github.com/aliraza485/jowy-factory-assistant.git](https://github.com/aliraza485/jowy-factory-assistant.git)
   cd jowy-factory-assistant

## Setup & Run

## 1. Install dependencies:

   pip install -r requirements.txt

## 2. Create a .env file in the project root and add your OpenAI API key:
   
   OPENAI_API_KEY=your_openai_api_key_here

## 4. Initialize the SQLite database:

   python init_db.py

## 5. Start the local server:
   
   uvicorn main:app --reload
## 6. Open http://127.0.0.1:8000/ in your browser to test the WhatsApp interface.
