from fastapi import FastAPI, Form, Response
from pydantic import BaseModel
from fastapi.responses import FileResponse
from twilio.twiml.messaging_response import MessagingResponse
from agent import run_agent

app = FastAPI(title="Jowy WhatsApp Factory Assistant Demo")


class ChatRequest(BaseModel):
    user_id: str = "demo_owner"
    message: str


@app.get("/")
def serve_ui():
    return FileResponse("index.html")


@app.post("/chat")
def local_chat(req: ChatRequest):
    """Local JSON endpoint for quick terminal/Swagger testing."""
    reply = run_agent(req.user_id, req.message)
    return {"reply": reply}


@app.post("/webhook")
async def twilio_whatsapp_webhook(
    From: str = Form(...),
    Body: str = Form(...),
):
    """Twilio WhatsApp Sandbox webhook endpoint."""
    reply_text = run_agent(user_id=From, message_text=Body)
    twiml = MessagingResponse()
    twiml.message(reply_text)
    return Response(content=str(twiml), media_type="application/xml")