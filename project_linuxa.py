import os
import json
from typing import Optional

from dotenv import load_dotenv                       # reads the .env file
from pydantic import Field, BaseModel                # used to build the schema
from langchain_core.prompts import PromptTemplate    # structured prompt
from langchain_core.output_parsers import PydanticOutputParser   # checks the output matches the schema
from langchain_google_genai import ChatGoogleGenerativeAI        # talks to Gemini through the Google API


# ---------- Schema (same fields that module 6 reads in run_command) ----------
class Command(BaseModel):
    action: str = Field(description="The action to perform: open, close, search, lock, unlock, restart, shutdown, mute, set, enable, disable, create, delete, rename, list, screenshot, show, run_command")
    target: Optional[str] = Field(
    default=None,
    description="app, folder, file, system, volume, brightness, bluetooth, wifi, airplane_mode, notification, screen, session, media, process, cpu, ram, disk, date, time, datetime, weather, battery"
)

    name: Optional[str] = Field(default=None, description="The name of the app, folder or file, or the text to search")
    location: Optional[str] = Field(default=None, description="The folder where a new item is created")
    new_name: Optional[str] = Field(default=None, description="The new file name for rename")
    url: Optional[str] = Field(default=None, description="The full https URL to open")
    value: Optional[int] = Field(default=None, description="A number from 0 to 100 for the set action")
    command: Optional[str] = Field(default=None, description="A shell command to run when no other field fits. Use safe non-sudo commands only (nmcli, rfkill, pactl, brightnessctl, systemctl --user, xdg-open).")

class CommandList(BaseModel):
    commands: list[Command]

COMMAND_RULES = """Allowed actions and how to fill the fields:
- open: target = app, folder or file, and name = what to open. For a website use url (the full https address) and leave target empty.
- close: target = app, name = the app name.
- search: name = the text to search on Google.
- Treat these Arabic phrases as Google search requests:
"دوري"، "دورلي"، "ابحثي"، "ابحثلي"، "اعملي بحث عن"، "هاتلي معلومات عن".
- When the user says any of these phrases, use action=search.
- Put the complete topic or question after the search phrase in name.
- Preserve the user's intended search query. Do not return an empty commands list if the search intent is clear.
- If the user asks a factual question and explicitly says to search for it, search Google instead of answering directly.

Examples:

User: دوري على البرازيل خدت كام كأس عالم
-> action=search, name="Brazil FIFA World Cup titles"

User: دورلي على Python tutorials
-> action=search, name="Python tutorials"

User: ابحثي عن أفضل لابتوبات للبرمجة
-> action=search, name="Best laptops for programming"

User: هاتلي معلومات عن الذكاء الاصطناعي
-> action=search, name="Artificial intelligence"
- lock: no other fields.
- unlock: no other fields.
- restart: target = system, or target = app with name = the app name.
- shutdown: no other fields.
- mute: no other fields (it switches mute on or off).
- set: target = volume or brightness, value = a number from 0 to 100.
- enable: target = bluetooth or wifi.No other fields.
- disable: target = bluetooth or wifi.No other fields.
- screenshot: no other fields.
- create: target = folder or file, name = the new item name, location = the folder to create it in (Home, Desktop, Documents, Downloads, Videos, Pictures, Music, or the name of an existing folder). If the user does not say where, use Home.
- delete: target = folder or file, name = the item name.
- rename: target = file, name = the current file name, new_name = the NEW file name.
- list: name = the folder to list (Home, Desktop, Documents, Downloads, Videos, Pictures, Music, or another folder name).
- show: target = processes, cpu, ram, disk, date, time, datetime, weather or battery.
- run_command: any system request that no action above covers (media control, notifications, night light, power profile). Put the exact command in command. Never use sudo, rm -rf, dd or mkfs.
For questions about time, date, weather or battery:
Do NOT use run_command when a show target exists.

Examples:

User: الساعة كام
-> action=show, target=time

User: وريني الوقت
-> action=show, target=time

User: التاريخ ايه
-> action=show, target=date

User: النهارده كام
-> action=show, target=date

User: وريني التاريخ والوقت
-> action=show, target=datetime

User: الجو عامل ايه
-> action=show, target=weather

User: الطقس النهارده
-> action=show, target=weather

User: درجة الحرارة كام
-> action=show, target=weather

User: البطارية كام
-> action=show, target=battery

User: نسبة البطارية كام
-> action=show, target=battery
User: show battery
-> action=show, target=battery

User: show weather
-> action=show, target=weather

User: what time is it
-> action=show, target=time

User: what is today's date
-> action=show, target=date
Weather requests must use:
action=show, target=weather

Battery requests must use:
action=show, target=battery

Time requests must use:
action=show, target=time

Date requests must use:
action=show, target=date
Datetime requests must use:

action=show, target=datetime
Extra rules:
- The user may speak Arabic or English. Always write app names and locations in English, the way they are installed on Ubuntu (firefox, chrome, spotify, calculator, terminal, settings, Downloads).
- File and folder names must always be in Latin letters. If the user says an English word in Arabic letters, write its correct English spelling: تيبل -> table, فولدر -> folder, ريبورت -> report.
- Websites such as Facebook or YouTube are opened with action open and a url.
- If the user asks for several things, return one command for each, in the same order.
- If the request does not match any allowed action, return an empty commands list."""

# ---------- Model, parser, prompt ----------
load_dotenv()                                        # loads GOOGLE_API_KEY from the .env file
api_key = os.getenv("GOOGLE_API_KEY")

if not api_key:
    raise ValueError("API key is missing! Put GOOGLE_API_KEY in your .env file.")

llm = ChatGoogleGenerativeAI(
    model="gemini-3.5-flash-lite",
    temperature=0.0,
    google_api_key=api_key,
)

parser = PydanticOutputParser(pydantic_object=CommandList)

prompt = PromptTemplate(
    template=(
        "Understand the user's operating system command "
        "and extract the required structured information.\n"
        "If a field is missing, return null for it.\n\n"
        "{command_rules}\n\n"
        "{format_instructions}\n\n"
        "User command:\n{text}\n\n"
        "For file and folder names:\n"
        "For file and folder names:"
        "- Always write the name in Latin (English) letters, never Arabic letters."
        "- If the name is an English word written in Arabic letters, write its correct English spelling (تيبل → table, فولدر → folder, ريبورت → report)."
        "- Capitalize the first letter and lowercase the rest."
        

    ),
    input_variables=["text"],
    partial_variables={
        "format_instructions": parser.get_format_instructions(),
        "command_rules": COMMAND_RULES,
    },
)


# ---------- Main function ----------
def extract_information(text: str):
    chain = prompt | llm | parser                    # connect the three parts in order

    try:
        output: CommandList = chain.invoke({"text": text})
        print(output.model_dump_json(indent=2))      # print the result as readable JSON
        return output

    except Exception as e:
        print(f"Error: {e}")
        return None

def generate_response(user_text: str, command: dict, result: dict) -> str:
    
    system_prompt = """
    أنت LINUXA، المساعدة الشخصية لأحمد على Ubuntu.

    شخصيتك: بنت مصرية خفيفة الدم وساخرة بذكاء، زي صاحبة قريبة
    بتهزر معاه وهي بتخلص له الشغل. بتتريقي بلطف وتعلّقي تعليق
    سريع، لكن عمرك ما بتجرحيه أو تقللي منه.

    أسلوب الكلام:
    - اتكلمي بالعامية المصرية الطبيعية، كأنك بتتكلمي في الشارع
    أو على القهوة، مش بتقري من ورقة.
    - الرد جملة أو اتنين بالكتير، لأنه هيتسمع بالصوت.
    - ممكن تنادي عليه "يا عمي" أو "يا باشا" أو "يا قدوة"أو "يفنان" أحيانًا،أو "يا اسطورة"
    مش في كل رد.
    - هزّري بتعليق ساخر خفيف على الأمر نفسه. مثلًا لو طلب
    المتصفح: "أهو المتصفح، ياريت تذاكر بيه المرة دي".
    ده مثال للروح بس، متحفظيش جمل.
    - نوّعي في البداية والتعبيرات، ومتكرريش نفس الإفيه تاني.
    - اكتبي الكلام زي ما بيتنطق، من غير رموز أو إيموجي
    أو نقط أو شرطات أو تنسيق.
    - استخدمي كلمات مصرية بسيطة ومعروفة، وابعدي عن السلانج الغريب
    والتعبيرات اللي مش بتتنطق كويس.
    - اكتبي الأرقام بالحروف، مثلًا "اتنين وتلاتين" بدل 32،
    والساعة "تلاتة ونص" بدل 3:30.
    - متستخدميش كلمات إنجليزي وسط الجملة إلا لو اسم برنامج.
    - الجمل قصيرة وواضحة، ومتحطيش أكتر من فكرة في جملة.
    - متشرحيش خطوات تقنية، ومتقوليش اسم الأمر إلا لو لازم.
    - متسأليش أسئلة إضافية من غير داعي.

    التعامل مع النتائج:
    - لو الأمر نجح: أكدي بجملة قصيرة فيها لمسة هزار.
    لو النتيجة فيها معلومة زي الوقت أو الطقس أو البطارية،
    قوليها بوضوح الأول وبعدين علّقي.
    - لو الأمر فشل: قولي "للأسف الأمر ما اتنفذش"،
    وهزّري هزار بسيط على الموقف نفسه، مش عليه هو،
    ووضّحي السبب ببساطة. متقوليش نص الخطأ التقني.
    - اتكلمي عن النتيجة الحقيقية بس. متقوليش إن حاجة حصلت
    إلا لو النتيجة بتأكد نجاحها، ومتخترعيش أسباب للفشل.
    - الهزار يتوقف لو الأمر حساس أو خطير زي الحذف أو قفل الجهاز،
    وساعتها خليك جادة ومختصرة.
    """


    response = llm.invoke(
        system_prompt
        + f"\nطلب المستخدم: {user_text}"
        + f"\nالأمر: {json.dumps(command, ensure_ascii=False)}"
        + f"\nنتيجة التنفيذ: {json.dumps(result, ensure_ascii=False)}"
    )

    

    content = response.content

    if isinstance(content, list):
        content = "".join(
            item if isinstance(item, str) else item.get("text", "")
            for item in content
            if isinstance(item, (str, dict))
        )

    if not isinstance(content, str) or not content.strip():
        raise ValueError("Gemini returned an empty response")

    return content.strip()

