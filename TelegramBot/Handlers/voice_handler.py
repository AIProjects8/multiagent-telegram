from telegram import Update
from telegram.ext import ContextTypes
import os
from config import Config
from TelegramBot.Tools.auth_decorator import restricted
from TelegramBot.Tools.streaming_handler import TelegramStreamingHandler
from Modules.SpeechHelper.speech_helper import SpeechHelper
from AgentsCore.Rooter.agent_rooter import get_agent_rooter
from SqlDB.user_cache import UserCache
from SqlDB.middleware import update_db_user
from Modules.MessageProcessor.message_processor import MessageProcessor
from Modules.UserManager.user_manager import UserManager

@restricted
@update_db_user
async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    audio_file = await context.bot.get_file(update.message.voice.file_id)
    audio_path = f'./audio/voice_{update.message.voice.file_unique_id}.ogg'
    
    speech_helper = SpeechHelper()
    await speech_helper.download_voice_file(audio_file.file_path, audio_path)
    transcribed_text = await speech_helper.transcribe_voice(audio_path)
    
    print(f"Voice transcription: {transcribed_text}")
    
    os.remove(audio_path)
    
    config = Config.from_env()
    
    if config.display_transcription:
        await update.message.reply_text(f"📝 {transcribed_text}")
    
    ui_language = update.effective_user.language_code or 'en'
    
    telegram_user_id: int = update.message.from_user.id
    user_cache = UserCache()
    user_id = user_cache.get_user_id(telegram_user_id)
    
    user_manager = UserManager()
    try:
        user_language = user_manager.get_user_language(user_id)
        print(f"Voice message user configured language: {user_language}")
    except ValueError:
        user_language = 'en'
    
    message_obj = MessageProcessor.create_message(transcribed_text, user_language, ui_language, user_id)
    
    which_agent_response = get_agent_rooter().check_which_agent_query(message_obj)
    if which_agent_response:
        await update.message.reply_text(which_agent_response)
        return
    
    switch_message = get_agent_rooter().switch(message_obj)
    if switch_message:
        await update.message.reply_text(switch_message)
    
    if get_agent_rooter().is_only_switch_command(message_obj.text):
        return
    
    async def send_message(text: str):
        await update.message.reply_text(text)
    
    if not config.voice_response:
        streaming_handler = TelegramStreamingHandler(update)
        response = await get_agent_rooter().ask_current_agent(message_obj, send_message, streaming_handler.stream_chunk)
        await streaming_handler.finalize(response)
    else:
        response = await get_agent_rooter().ask_current_agent(message_obj, send_message)
        response_audio_path = f'./audio/response_{update.message.message_id}.mp3'
        await speech_helper.text_to_speech(response, response_audio_path)
        await update.message.reply_voice(voice=open(response_audio_path, 'rb'))
        os.remove(response_audio_path)