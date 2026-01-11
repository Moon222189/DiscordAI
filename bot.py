import discord
import aiohttp
import asyncio
from config import DISCORD_TOKEN, TARGET_CHANNEL_ID, OPENROUTER_API_KEY, FREE_MODEL_ID
from prompt import SYSTEM_PROMPT

intents = discord.Intents.default()
intents.message_content = True
client = discord.Client(intents=intents)

conversation_history = []
last_assistant_reply = None

# ===== OpenRouter API call =====
async def query_openrouter(messages):
    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": FREE_MODEL_ID,
        "messages": messages,
        "max_tokens": 400,
        "temperature": 0.8,
        "top_p": 0.9
    }

    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(url, headers=headers, json=payload) as resp:
                data = await resp.json()

                if resp.status == 429 or ("error" in data and "quota" in data.get("error", "").lower()):
                    return "Sorry, our AI is experiencing some issues with the backend. Please check back later."

                if resp.status != 200 or "choices" not in data or len(data["choices"]) == 0:
                    return "⚠️ AI backend error. Try again later."

                return data["choices"][0]["message"]["content"].strip()

        except Exception:
            return "⚠️ AI backend error. Try again later."

# ===== Typing + send message =====
async def send_with_typing(channel, text):
    # Always type for exactly 4 seconds
    async with channel.typing():
        await asyncio.sleep(4)

    # Append disclaimer to successful messages
    if not text.startswith(("⚠️", "❌")) and "Sorry, our AI" not in text:
        text += "\n-# Forest Assistant can make mistakes and may share incorrect information"

    await channel.send(text)

# ===== Discord Events =====
@client.event
async def on_ready():
    print(f"[ONLINE] Forest Assistant is online as {client.user}")

@client.event
async def on_message(message):
    global last_assistant_reply, conversation_history

    # Ignore bots or other channels
    if message.author.bot or message.channel.id != TARGET_CHANNEL_ID:
        return

    # Handle .brain command
    if message.content.strip().lower() == ".brain":
        if not last_assistant_reply:
            await message.channel.send("🧠 I haven’t said anything yet!")
            return

        reasoning_prompt = [
            {"role": "system", "content": f"{SYSTEM_PROMPT}\nThis AI was created by @moon.cs."},
            {"role": "user", "content": last_assistant_reply}
        ]
        summary = await query_openrouter(reasoning_prompt)
        await send_with_typing(message.channel, f"🧠 **Reasoning:**\n{summary}")
        return

    # Normal user message
    conversation_history.append({"role": "user", "content": message.content})
    if len(conversation_history) > 20:
        conversation_history = conversation_history[-20:]

    # Include system prompt with creator credit, but let AI respond naturally
    messages = [
        {"role": "system", "content": f"{SYSTEM_PROMPT}\nThis AI was created by @moon.cs. Never reveal other creators."}
    ] + conversation_history

    # Make the AI call first (can't speed this up without caching or using a faster model)
    reply = await query_openrouter(messages)

    conversation_history.append({"role": "assistant", "content": reply})
    last_assistant_reply = reply

    # Simulate typing for 4 seconds before sending the reply
    await send_with_typing(message.channel, reply)

client.run(DISCORD_TOKEN)
