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
    # one command that the OS should run
    action: str = Field(description="The action to perform: open, close, search, lock, restart, shutdown, mute, set, create, delete, rename, list or show")
    target: Optional[str] = Field(default=None, description="What the action applies to: app, folder, file, system, volume, brightness, processes, cpu, ram or disk")
    name: Optional[str] = Field(default=None, description="The name of the app, folder or file, or the text to search")
    location: Optional[str] = Field(default=None, description="The folder where a new item is created")
    new_name: Optional[str] = Field(default=None, description="The new file name for rename")
    url: Optional[str] = Field(default=None, description="The full https URL to open")
    value: Optional[int] = Field(default=None, description="A number from 0 to 100 for the set action")


class CommandList(BaseModel):
    commands: list[Command]


# ---------- Rules: what module 6 really supports (see contract.md) ----------
COMMAND_RULES = """Allowed actions and how to fill the fields:
- open: target = app, folder or file, and name = what to open. For a website use url (the full https address) and leave target empty.
- close: target = app, name = the app name.
- search: name = the text to search on Google.
- lock: no other fields.
- restart: target = system, or target = app with name = the app name.
- shutdown: no other fields.
- mute: no other fields (it switches mute on or off).
- set: target = volume or brightness, value = a number from 0 to 100.
- create: target = folder or file, name = the new item name, location = the folder to create it in (Home, Desktop, Documents, Downloads, Videos, Pictures, Music, or the name of an existing folder). If the user does not say where, use Home.
- delete: target = folder or file, name = the item name.
- rename: target = file, name = the current file name, new_name = the NEW file name.
- list: name = the folder to list (Home, Desktop, Documents, Downloads, Videos, Pictures, Music, or another folder name).
- show: target = processes, cpu, ram or disk.

Extra rules:
- The user may speak Arabic or English. Always write app names and locations in English, the way they are installed on Ubuntu (for example firefox, chrome, spotify, calculator, terminal, settings, Downloads). Keep file and folder names exactly as the user said them.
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
        "User command:\n{text}"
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


# ---------- Tests (run only when you start this file directly) ----------
if __name__ == "__main__":
    tests = [
        "إفتحلي التيكتوك بعدين ادخل ع جهات الإتصال هاتلي رقم منال السيد",
        "Create a file named notes.txt in Documents",
        "إفتحلي الفيسبوك",
        "افتح TikTok وعلي الصوت لـ 70%",
        "امسح ملف old.txt",
        "غيّر اسم ملف a.txt لـ b.txt",
    ]

    for i, test in enumerate(tests, start=1):
        print(f"================ TEST CASE {i} ================")
        extract_information(test)
