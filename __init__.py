from anki.cards import Card
from anki.notes import Note
from aqt import dialogs, gui_hooks, mw
from aqt.browser import Browser, Column
from aqt.qt import QApplication
from aqt.reviewer import Reviewer
from aqt.utils import tooltip

FIELD_NAME = "LearningHistory"
SYMBOLS = ['✕', '△', '◯', '◎']

CUSTOM_COLUMN_KEY = "learning_history_col"
CUSTOM_COLUMN_NAME = "LearningHistory"

last_clicked_card_id = None


def _refresh_open_browsers() -> None:
    """開いているブラウザがあれば表示を更新する"""
    try:
        browsers: list[Browser] = []

        # 1. dialogs._dialogs から開いている Browser を取得
        open_dialog = dialogs._dialogs.get("Browser")
        if open_dialog:
            inst = open_dialog[1] if isinstance(open_dialog, (tuple, list)) and len(open_dialog) > 1 else open_dialog
            if isinstance(inst, Browser):
                browsers.append(inst)

        # 2. フォールバックとしてトップレベルウィジェットからも走査
        app = QApplication.instance()
        if app:
            for widget in app.topLevelWidgets():
                if isinstance(widget, Browser) and widget not in browsers:
                    browsers.append(widget)

        for win in browsers:
            if hasattr(win, "table") and hasattr(win.table, "reset"):
                win.table.reset()
            elif hasattr(win, "search"):
                win.search()
    except Exception:
        pass


def log_symbol(sym: str) -> None:
    """シンボルをノートに追加する共通処理"""
    global last_clicked_card_id

    if not mw.reviewer or not mw.reviewer.card:
        return

    card = mw.reviewer.card
    note = card.note()

    # 解答面（裏面）が表示されている時のみ実行
    if mw.reviewer.state != "answer":
        return

    if FIELD_NAME in note and card.id != last_clicked_card_id:
        last_clicked_card_id = card.id
        note[FIELD_NAME] += sym
        mw.col.update_note(note)
        _refresh_open_browsers()
        mw.reviewer._redraw_current_card()
        tooltip(f"Logged '{sym}' to {FIELD_NAME}", period=1200)


def on_show_question(card: Card) -> None:
    """質問面が表示されたらコンテナを削除"""
    js_code = """
    var oldDiv = document.getElementById('lh-buttons-container');
    if (oldDiv) oldDiv.remove();
    """
    if mw.reviewer:
        mw.reviewer.web.eval(js_code)


def on_show_answer(card: Card) -> None:
    """解答面が表示されたらボタンを表示"""
    global last_clicked_card_id
    note = card.note()

    if FIELD_NAME not in note:
        return

    already_clicked = "true" if (card.id == last_clicked_card_id) else "false"

    js_code = f"""
    (function() {{
        var oldDiv = document.getElementById('lh-buttons-container');
        if (oldDiv) oldDiv.remove();

        var div = document.createElement('div');
        div.id = 'lh-buttons-container';

        div.style.display = 'flex';
        div.style.flexDirection = 'row';
        div.style.flexWrap = 'nowrap';
        div.style.justifyContent = 'center';
        div.style.alignItems = 'center';
        div.style.gap = '8px';
        div.style.padding = '4px 0 0 0';
        div.style.margin = '8px auto 0 auto';
        div.style.borderTop = '1px solid var(--border, #e0e0e0)';
        div.style.maxWidth = '100%';
        div.style.boxSizing = 'border-box';

        var symbols = {str(SYMBOLS)};
        var alreadyClicked = {already_clicked};

        symbols.forEach(function(sym) {{
            var btn = document.createElement('button');
            btn.className = 'lh-btn';
            btn.innerText = sym;

            btn.style.display = 'flex';
            btn.style.alignItems = 'center';
            btn.style.justifyContent = 'center';
            btn.style.width = '44px';
            btn.style.height = '30px';
            btn.style.flexShrink = '0';
            btn.style.fontSize = '16px';
            btn.style.borderRadius = '4px';
            btn.style.border = '1px solid #bbb';
            btn.style.backgroundColor = 'var(--canvas, #f5f5f5)';
            btn.style.color = 'var(--text-main, #000)';

            if (alreadyClicked) {{
                btn.disabled = true;
                btn.style.opacity = '0.4';
                btn.style.cursor = 'not-allowed';
            }} else {{
                btn.style.cursor = 'pointer';
                btn.onclick = function() {{
                    var btns = document.querySelectorAll('.lh-btn');
                    btns.forEach(function(b) {{
                        b.disabled = true;
                        b.style.opacity = '0.4';
                        b.style.cursor = 'not-allowed';
                    }});
                    pycmd('lh_add_symbol:' + sym);
                }};
            }}
            div.appendChild(btn);
        }});

        var historyContainer = document.querySelector('.history-container');

        if (historyContainer) {{
            historyContainer.parentNode.insertBefore(div, historyContainer.nextSibling);
        }} else {{
            var cardContainer = document.getElementById('qa') || document.body;
            cardContainer.appendChild(div);
        }}

        document.body.style.paddingBottom = "0px";
        document.body.style.marginBottom = "0px";
        document.documentElement.style.paddingBottom = "0px";
        document.documentElement.style.marginBottom = "0px";

        var qa = document.getElementById('qa');
        if (qa) {{
            qa.style.paddingBottom = "0px";
            qa.style.marginBottom = "0px";
        }}

        var cardFrame = document.querySelector('.card');
        if (cardFrame) {{
            cardFrame.style.paddingBottom = "8px";
            cardFrame.style.marginBottom = "4px";
        }}
    }})();
    """

    if mw.reviewer:
        mw.reviewer.web.eval(js_code)


def on_js_message(handled, message, context):
    """JavaScriptからのボタンクリック通知を処理"""
    if not message.startswith("lh_add_symbol:"):
        return handled

    sym = message.split(":", 1)[1]
    log_symbol(sym)
    return (True, None)


def extended_shortcut_keys(reviewer):
    """Ankiの_shortcutKeysメソッドを拡張して独自キーを追加"""
    original_keys = reviewer._old_shortcutKeys() if hasattr(reviewer, "_old_shortcutKeys") else []

    # Macにおける "Meta" は 物理 Control キー (^) を指します
    custom_keys = [
        ("Meta+1", lambda: log_symbol(SYMBOLS[0])),
        ("Meta+2", lambda: log_symbol(SYMBOLS[1])),
        ("Meta+3", lambda: log_symbol(SYMBOLS[2])),
        ("Meta+4", lambda: log_symbol(SYMBOLS[3])),
    ]
    return original_keys + custom_keys


if not hasattr(Reviewer, "_lh_patched"):
    Reviewer._old_shortcutKeys = Reviewer._shortcutKeys
    Reviewer._shortcutKeys = extended_shortcut_keys
    Reviewer._lh_patched = True


def get_learning_history_text(note: Note) -> str:
    """ノートに LearningHistory フィールドがあれば値を返し、なければ空文字を返す"""
    if FIELD_NAME not in note:
        return ""
    raw_val = note[FIELD_NAME] or ""
    return raw_val.strip()


def _build_history_column() -> Column:
    """BrowserColumns.Column メッセージを生成する"""
    col = Column()
    col.cards_mode_label = CUSTOM_COLUMN_NAME
    col.notes_mode_label = CUSTOM_COLUMN_NAME
    return col


def on_browser_did_fetch_columns(columns: dict) -> None:
    """ブラウザの列一覧に LearningHistory 列を追加する"""
    if CUSTOM_COLUMN_KEY not in columns:
        columns[CUSTOM_COLUMN_KEY] = _build_history_column()


def _resolve_column_index(columns, key: str) -> int:
    """columns が dict またはシーケンスのどちらでも対象キーの列インデックスを返す"""
    if isinstance(columns, dict):
        keys = list(columns.keys())
        return keys.index(key) if key in keys else -1
    if hasattr(columns, "index"):
        try:
            return columns.index(key)
        except ValueError:
            return -1
    return -1


def _set_cell_text(cell, text: str) -> None:
    """aqt.browser.table.Cell オブジェクトに文字列をセットする"""
    for attr in ("text", "value", "label"):
        if hasattr(cell, attr):
            setattr(cell, attr, text)
            return


def on_browser_did_fetch_row(card_or_note_id, is_note: bool, row, columns) -> None:
    """各行の LearningHistory 列セルに値をセットする"""
    col_index = _resolve_column_index(columns, CUSTOM_COLUMN_KEY)
    if col_index < 0:
        return

    try:
        cells = getattr(row, "cells", None)
        if not cells or col_index >= len(cells):
            return

        if is_note:
            note = mw.col.get_note(card_or_note_id)
        else:
            card = mw.col.get_card(card_or_note_id)
            note = card.note()

        text = get_learning_history_text(note)
        _set_cell_text(cells[col_index], text)
    except Exception:
        pass


# Hook登録
gui_hooks.reviewer_did_show_question.append(on_show_question)
gui_hooks.reviewer_did_show_answer.append(on_show_answer)
gui_hooks.webview_did_receive_js_message.append(on_js_message)
gui_hooks.browser_did_fetch_columns.append(on_browser_did_fetch_columns)
gui_hooks.browser_did_fetch_row.append(on_browser_did_fetch_row)