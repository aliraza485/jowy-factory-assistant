# Jowy — Arabic WhatsApp AI Factory Assistant

A FastAPI + SQLite + OpenAI tool-calling prototype built to manage Egyptian garment/denim factory inventory, sales, and customer balances in natural Egyptian Arabic.

## Setup & Run

## 1. Install dependencies:

   pip install fastapi uvicorn openai python-dotenv openpyxl

## 2. Create a .env file in the project root and add your OpenAI API key:
   
   OPENAI_API_KEY=your_openai_api_key_here

## 4. Initialize the SQLite database:

   python init_db.py

## 5. Start the local server:
   
   uvicorn main:app --reload
## 6. Open http://127.0.0.1:8000/ in your browser to test the WhatsApp interface.
