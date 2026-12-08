"""Spectre-only administrator approval and durable Sheets export."""
import asyncio
import logging
import os
import re
from weakref import WeakKeyDictionary
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import BadRequest
from telegram.ext import CallbackQueryHandler

from bot.background_ocr import control_lock
from bot.brand_sheets import signed
from bot.queue_moves import checkpoint

logger = logging.getLogger(__name__)
_LOCKS = WeakKeyDictionary()


def keyboard(code):
    return InlineKeyboardMarkup([[
        InlineKeyboardButton('✅ Tasdiqlash', callback_data=f'spectre:approve:{code}'),
        InlineKeyboardButton('❌ Rad etish', callback_data=f'spectre:reject:{code}'),
    ]])


def stage(context, data, code, group_id, text):
    return context.bot_data.setdefault('spectre_reviews', {}).setdefault(code, {
        'code': code, 'group_id': str(group_id), 'message_id': None,
        'text': text, 'status': 'pending',
        'payload': {'code': code, 'kind': 'spectre',
            'created_at': datetime.now(ZoneInfo('Asia/Tashkent')).isoformat(timespec='seconds'), 'fields': {
            target: (''.join(str(data[source]).split()).upper() if target == 'plate' else str(data[source]))
            for target, source in (('name', 'b_name'), ('phone', 'b_phone'),
                ('model', 'b_model'), ('year', 'b_year'), ('color', 'b_color'), ('plate', 'b_plate'))}},
    })


def status_text(record):
    labels = {'pending': '⏳ Operator qarorini kutmoqda',
              'approved': '✅ Tasdiqlandi. Jadvalga yuborish navbatida.',
              'exported': '✅ Tasdiqlandi va Google Sheetsga yozildi.',
              'rejected': '❌ Rad etildi. Jadvalga yozilmaydi.'}
    return record['text'] + '\n\n' + labels[record['status']]


async def refresh(context, record):
    if not record.get('message_id') or record.get('displayed_status') == record['status']:
        return
    try:
        await context.bot.edit_message_text(
            chat_id=record['group_id'], message_id=record['message_id'],
            text=status_text(record), parse_mode='HTML',
            reply_markup=keyboard(record['code']) if record['status'] == 'pending' else None)
    except BadRequest as error:
        if 'not modified' not in str(error).lower():
            logger.warning('Spectre decision display pending (%s)', type(error).__name__)
            return
    except Exception as error:
        logger.warning('Spectre decision display pending (%s)', type(error).__name__)
        return
    record['displayed_status'] = record['status']
    await checkpoint(context)


async def on_review(update, context):
    query = update.callback_query
    if not query or not query.message:
        return
    match = re.fullmatch(r'spectre:(approve|reject):(TF-\d{6,})', query.data or '')
    chat, user = update.effective_chat, update.effective_user
    if not match or not chat or chat.type not in ('group', 'supergroup') or not user or getattr(query.message, 'sender_chat', None):
        await query.answer('Operator aniqlanmadi.', show_alert=True)
        return
    action, code = match.groups()
    async with control_lock(chat.id, query.message.message_id):
        record = context.bot_data.get('spectre_reviews', {}).get(code)
        if not record or record['group_id'] != str(chat.id) or record['message_id'] != query.message.message_id:
            await query.answer('Ariza topilmadi yoki tugma eskirgan.', show_alert=True)
            return
        try:
            member = await context.bot.get_chat_member(chat.id, user.id)
        except Exception:
            await query.answer('Administrator huquqini tekshirib bo‘lmadi.', show_alert=True)
            return
        if member.status not in ('administrator', 'creator'):
            await query.answer('Faqat guruh administratori tasdiqlaydi.', show_alert=True)
            return
        if record['status'] == 'pending':
            record['status'] = 'approved' if action == 'approve' else 'rejected'
            if not await checkpoint(context):
                record['status'] = 'pending'
                await query.answer('Qaror saqlanmadi. Qayta urinib ko‘ring.', show_alert=True)
                return
        await query.answer('Qaror saqlangan.')
        await refresh(context, record)


def configuration():
    url = (os.environ.get('SPECTRE_SHEETS_WEBHOOK_URL') or os.environ.get('KONKURS_SHEETS_WEBHOOK_URL', '')).strip()
    secret = (os.environ.get('SPECTRE_SHEETS_SECRET') or os.environ.get('KONKURS_SHEETS_SECRET', '')).strip()
    if not url and not secret:
        return None
    if not re.fullmatch(r'https://script\.google\.com/macros/s/[A-Za-z0-9_-]+/exec', url) or not re.fullmatch(r'[A-Za-z0-9_-]{32,256}', secret):
        raise ValueError('Invalid spectre Sheets configuration')
    return url, secret


async def post_export(client, url, secret, payload):
    response = await client.post(url, json=signed(payload, secret))
    if response.status_code in (302, 303):
        target = httpx.URL(response.headers['location'])
        if target.scheme != 'https' or target.host != 'script.googleusercontent.com' or target.userinfo:
            raise ValueError('Untrusted result redirect')
        response = await client.get(str(target))
    response.raise_for_status()
    try:
        result = response.json()
    except ValueError:
        logger.warning('Spectre Sheets rejection: non_json_response')
        raise
    if not isinstance(result, dict):
        logger.warning('Spectre Sheets rejection: invalid_response')
        raise ValueError('Invalid export response')
    if result.get('ok') is not True or result.get('code') != payload['code']:
        allowed = {'R1', 'R2', 'R3', 'R4', 'R5', 'R6', 'R7', 'R8', 'R9', 'R10',
                   'spectre_fields', 'spectre_date', 'spectre_tab', 'spectre_headers',
                   'spectre_conflict', 'spectre_row_changed'}
        reason = result.get('reason')
        safe_reason = reason if isinstance(reason, str) and reason in allowed else 'unknown'
        logger.warning('Spectre Sheets rejection: %s', safe_reason)
        raise ValueError('Spectre export not acknowledged')


async def flush(context):
    lock = _LOCKS.setdefault(asyncio.get_running_loop(), asyncio.Lock())
    if lock.locked():
        return
    async with lock:
        try:
            config = configuration()
        except ValueError:
            logger.warning('Spectre Sheets configuration needs attention')
            return
        for record in list(context.bot_data.get('spectre_reviews', {}).values()):
            if record['status'] == 'pending' or not record.get('message_id'):
                continue
            async with control_lock(record['group_id'], record['message_id']):
                if record['status'] == 'approved' and config:
                    try:
                        # Reconfirm durable approval before sending private data.
                        if not await checkpoint(context):
                            continue
                        async with httpx.AsyncClient(timeout=20, follow_redirects=False, trust_env=False) as client:
                            await post_export(client, *config, record['payload'])
                        record['status'] = 'exported'
                        await checkpoint(context)
                    except Exception as error:
                        logger.warning('Spectre Sheets export pending (%s)', type(error).__name__)
                await refresh(context, record)


def handler():
    return CallbackQueryHandler(on_review, pattern=r'^spectre:(?:approve|reject):TF-\d{6,}$')
