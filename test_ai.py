import os
from dotenv import load_dotenv
from openai import OpenAI

# Load your keys
load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Ask AI to generate a fake camera summary
response = client.chat.completions.create(
    model="gpt-4o",
    messages=[
        {
            "role": "user",
            "content": """You are a home security assistant. 
            Generate a sample daily camera summary for a home with 1 camera at the front door.
            Make it realistic with times and events."""
        }
    ]
)

summary = response.choices[0].message.content
print("✅ AI is working! Here's a sample summary:\n")
print(summary)