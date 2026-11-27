import json
import os
from datetime import datetime
from openai import OpenAI
from dotenv import load_dotenv
from tools import (
    get_inventory_status,
    get_sales_summary,
    record_sale,
    get_factory_overview,
)

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# In-memory conversation history per WhatsApp phone number
SESSIONS: dict[str, list[dict]] = {}

TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "get_inventory_status",
            "description": "Check current warehouse stock levels and reorder alerts for all products or a specific product.",
            "parameters": {
                "type": "object",
                "properties": {
                    "product_query": {
                        "type": "string",
                        "description": "Optional product code (e.g., T001) or Arabic product name (e.g., جينز كلاسيك, جاكيت). Omit to list all products.",
                    }
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_sales_summary",
            "description": "Get sales totals and transactions for today, all time, or a specific date/customer/product.",
            "parameters": {
                "type": "object",
                "properties": {
                    "date_filter": {
                        "type": "string",
                        "description": "'today' for today's sales, 'all' for all recorded sales, or a date in YYYY-MM-DD format.",
                    },
                    "customer_query": {
                        "type": "string",
                        "description": "Optional customer/distributor name filter.",
                    },
                    "product_query": {
                        "type": "string",
                        "description": "Optional product code or Arabic name filter.",
                    },
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "record_sale",
            "description": "Record a new sale when the factory owner reports selling items to a customer or distributor.",
            "parameters": {
                "type": "object",
                "properties": {
                    "product_query": {
                        "type": "string",
                        "description": "Product code (T001..T005) or Arabic name (e.g., جينز كلاسيك, جينز سليم, جاكيت دينيم, بنطلون جينز واسع, شورت جينز).",
                    },
                    "quantity": {
                        "type": "integer",
                        "description": "Number of pieces sold.",
                    },
                    "customer_name": {
                        "type": "string",
                        "description": "Customer or distributor name (e.g., محل الأمانة للجينز, معرض النور, أ.محمد). Defaults to 'عميل مباشر' if omitted.",
                    },
                    "sale_date": {
                        "type": "string",
                        "description": "Optional YYYY-MM-DD date. Defaults to today.",
                    },
                },
                "required": ["product_query", "quantity"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_factory_overview",
            "description": "Get overall factory KPIs: total sales, returns, net sales, worker wages, and customer account balances.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]

TOOL_DISPATCH = {
    "get_inventory_status": get_inventory_status,
    "get_sales_summary": get_sales_summary,
    "record_sale": record_sale,
    "get_factory_overview": get_factory_overview,
}


def get_system_prompt() -> str:
    today = datetime.now().strftime("%Y-%m-%d")
    return f"""أنت "جوي" (Jowy)، مساعد ذكي لإدارة مصانع الملابس الجاهزة عبر واتساب.
تاريخ اليوم: {today}

قواعد المحادثة:
1. اتكلم باللهجة المصرية العامية الطبيعية والمحترمة زي ما أصحاب المصانع بيتكلموا، ولو المستخدم كتب بالفصحى رد عليه بأسلوب واضح ومناسب.
2. ردودك لازم تكون مختصرة، منظمة، ومناسبة لشاشة الواتساب (استخدم نقاط بسيطة وأرقام واضحة بالجنيه المصري، والكميات بالـ "قطعة" مش بالجنيه).
3. اعتمد دايمًا على الأدوات (Tools) المتاحة لقراءة المخزن والمبيعات وتسجيل أي حركة بيع جديدة — ماتخمنش أي أرقام من عندك.
4. الأصناف والموديلات الموجودة في المصنع (لو المستخدم قال "موديل 1" إلى "موديل 5" المقصود T001 إلى T005 بالترتيب):
  - T001 (موديل 1): جينز كلاسيك (350 جنيه)
  - T002 (موديل 2): جينز سليم (365 جنيه)
  - T003 (موديل 3): جاكيت دينيم (480 جنيه)
  - T004 (موديل 4): بنطلون جينز واسع (390 جنيه)
  - T005 (موديل 5): شورت جينز (260 جنيه)
5. ممنوع تمامًا تفترض أو تسحب اسم الصنف من سؤال سابق مختلف (مثلاً لو المستخدم سأل عن موديل 5 وبعدها قال "محمد أخد 3 قطع"، ما تفترضش إنه يقصد موديل 5). لو الرسالة ناقصة الصنف أو الموديل (زي "محمد أخد 3 قطع وهيدفع بكرة" أو "بعت 20 بنطلون جينز" بدون تحديد أي موديل جينز: كلاسيك ولا سليم ولا واسع؟) أو ناقصة الكمية (زي "بعت لأحمد")، اسأله الأول بوضوح عن الصنف/الموديل والكمية.
6. خطوة تأكيد إجبارية قبل الحفظ: حتى لو المستخدم حدد الصنف والكمية بوضوح (مثلاً "بعت 20 بنطلون جينز موديل 1 لأحمد")، ممنوع تستدعي أداة record_sale فورًا! لازم الأول تعرض ملخص العملية وتسأله للتأكيد قبل ما تسجل أي حاجة في قاعدة البيانات، بالشكل ده:
  "تمام، مراجعة قبل التسجيل:
  • العميل: أحمد (أو 'عميل مباشر' لو محددش اسم)
  • الصنف: موديل 1 (جينز كلاسيك)
  • الكمية: 20 قطعة
  • الإجمالي: 7,000 جنيه
  • الدفع: فوري (أو 'آجل - غير مدفوع' لو ذكر إنه هيدفع بعدين)
  أأكد وأسجل العملية؟"
7. استدعِ أداة record_sale فقط بعد ما المستخدم يرد بالموافقة الصريحة (زي: "أيوه"، "تمام"، "سجل"، "موافق"، "أوكي"). ولو طلب تعديل في الكمية أو الصنف، عدل الملخص واسأله للتأكيد تاني.
8. بعد الحفظ الفعلي بأداة record_sale، أكد له تسجيل العملية والرصيد المتبقي في المخزن بالقطعة، ولو الرصيد المتبقي وصل لحد إعادة الطلب أو أقل نبهه بلطف في آخر الرسالة.
"""


def run_agent(user_id: str, message_text: str) -> str:
    history = SESSIONS.setdefault(user_id, [])
    history.append({"role": "user", "content": message_text})

    # Keep last 10 turns to stay fast & ultra-low cost
    messages = [{"role": "system", "content": get_system_prompt()}] + history[-10:]

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        tools=TOOLS_SCHEMA,
        tool_choice="auto",
        temperature=0.2,
    )

    msg = response.choices[0].message

    while msg.tool_calls:
        messages.append(msg)
        for tc in msg.tool_calls:
            fn_name = tc.function.name
            fn_args = json.loads(tc.function.arguments or "{}")
            tool_fn = TOOL_DISPATCH.get(fn_name)
            result = tool_fn(**fn_args) if tool_fn else {"error": f"Unknown tool {fn_name}"}
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages,
            tools=TOOLS_SCHEMA,
            tool_choice="auto",
            temperature=0.2,
        )
        msg = response.choices[0].message

    reply = msg.content or "حصلت مشكلة بسيطة، جرب تبعت الرسالة تاني."
    history.append({"role": "assistant", "content": reply})
    return reply