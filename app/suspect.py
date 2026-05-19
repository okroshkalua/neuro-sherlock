from __future__ import annotations
from .models import CaseBible, GameSession
from .llm import gemini

def _rule_reply(case: CaseBible, player_message: str) -> str:
    q = player_message.lower()
    cid = case.id
    if cid == 'clinic_poison':
        if any(x in q for x in ['08:40','8:40','где','алиби','терминал']):
            return 'Я ушла в 08:15 и к терминалу в 08:40 не подходила. Картой мог воспользоваться кто-то другой.'
        if any(x in q for x in ['мотив','жалоб','конфликт','пациент']):
            return 'Жалоба была неприятной, но это не мотив травить пациента.'
        if any(x in q for x in ['ключ','седатив','доза','улика']):
            return 'Ключом пользовались по смене, это не доказывает, что я меняла дозировку.'
        return case.opening_statement
    if cid == 'server_room':
        if any(x in q for x in ['23:30','23:34','где','алиби','сервер']):
            return 'В 22:00 я уехал домой. В серверной в 23:30 меня не было, карту могли клонировать.'
        if any(x in q for x in ['мотив','повыш','угроз','чат']):
            return 'Про повышение я злился, но сообщение было сарказмом, не планом саботажа.'
        if any(x in q for x in ['backup','бэкап','лог','ключ-карта','доступ']):
            return 'Логи не всегда показывают физического человека. Доступ могли использовать удалённо.'
        return case.opening_statement
    if any(x in q for x in ['21:00','девят','где','алиби']):
        return 'Я был в библиотеке в 21:00. К витрине не подходил и камер там не видел.'
    if any(x in q for x in ['мотив','деньг','долг','страхов']):
        return 'Деньги мне были нужны, но это не значит, что я пошёл бы на кражу.'
    if any(x in q for x in ['улика','камера','видео','ключ','нож','сервер']):
        return 'Улики можно трактовать по-разному. Я ничего важного не скрываю.'
    return case.opening_statement

def suspect_reply(case: CaseBible, session: GameSession, player_message: str) -> tuple[str, str]:
    prompt = f'''Ты подозреваемый в игре-допросе. Не выходи за Case Bible. Не решай, выиграл ли игрок.
Case Bible truth: {case.truth}
Timeline: {case.timeline}
Evidence: {[e.model_dump() for e in case.evidence]}
Allowed lies: {case.allowed_lies}
Deny/allow: {case.deny_allow_matrix}
Profile: {case.suspect_profile}
Игрок: {player_message}
Ответь коротко от первого лица, без новых фактов вне bible.'''
    try:
        text = gemini.generate(prompt).strip()
        if text:
            return text[:1200], 'gemini'
    except Exception:
        pass
    return _rule_reply(case, player_message), 'fallback'
