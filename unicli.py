#!/usr/bin/env python3
import sys
import curses
import unicodedata
import subprocess
import re

def copy_to_clipboard(text: str):
    """Copies given string directly to macOS clipboard using pbcopy."""
    try:
        process = subprocess.Popen(['pbcopy'], stdin=subprocess.PIPE)
        process.communicate(input=text.encode('utf-8'))
    except Exception:
        pass

class UnicodeDatabase:
    def __init__(self):
        self.entries = []
        for cp in range(0x0000, 0x10FFFF + 1):
            char = chr(cp)
            try:
                name = unicodedata.name(char)
                flat_name = re.sub(r'[^A-Z0-9]', '', name)
                self.entries.append({
                    'char': char,
                    'cp': cp,
                    'hex': f"{cp:04X}",
                    'name': name,
                    'flat_name': flat_name
                })
            except ValueError:
                continue

    def get_details(self, entry):
        char = entry['char']
        cp = entry['cp']
        
        cat_map = {
            'Lu': 'Letter, Uppercase', 'Ll': 'Letter, Lowercase', 'Lt': 'Letter, Titlecase',
            'Lm': 'Letter, Modifier', 'Lo': 'Letter, Other', 'Mn': 'Mark, Nonspacing',
            'Mc': 'Mark, Spacing Combining', 'Me': 'Mark, Enclosing', 'Nd': 'Number, Decimal Digit',
            'Nl': 'Number, Letter', 'No': 'Number, Other', 'Pc': 'Punctuation, Connector',
            'Pd': 'Punctuation, Dash', 'Ps': 'Punctuation, Open', 'Pe': 'Punctuation, Close',
            'Pi': 'Punctuation, Initial quote', 'Pf': 'Punctuation, Final quote',
            'Po': 'Punctuation, Other', 'Sm': 'Symbol, Math', 'Sc': 'Symbol, Currency',
            'Sk': 'Symbol, Modifier', 'So': 'Symbol, Other', 'Zs': 'Separator, Space',
            'Zl': 'Separator, Line', 'Zp': 'Separator, Paragraph', 'Cc': 'Other, Control',
            'Cf': 'Other, Format', 'Cs': 'Other, Surrogate', 'Co': 'Other, Private Use'
        }
        
        cat_code = unicodedata.category(char)
        category = f"{cat_code} ({cat_map.get(cat_code, 'Unknown')})"
        bidi = unicodedata.bidirectional(char) or 'None'
        east_asian = unicodedata.east_asian_width(char)
        
        utf8_hex = ' '.join(f"{b:02X}" for b in char.encode('utf-8'))
        utf16_hex = ' '.join(f"{b:02X}" for b in char.encode('utf-8'))
        python_js_esc = f"\\u{entry['hex']}" if cp <= 0xFFFF else f"\\U{cp:08X}"

        return {
            'char': char,
            'name': entry['name'],
            'codepoint': f"U+{entry['hex']}",
            'hex': entry['hex'],
            'decimal': str(cp),
            'utf8': utf8_hex,
            'utf16': utf16_hex,
            'html_dec': f"&#{cp};",
            'html_hex': f"&#x{entry['hex']};",
            'css': f"\\{entry['hex']}",
            'python_js': python_js_esc,
            'category': category,
            'bidi': bidi,
            'width': east_asian
        }

    def search(self, query, limit=500):
        query_str = query.strip()
        if not query_str:
            return self.entries[:limit]

        if len(query_str) == 1:
            cp = ord(query_str)
            return [e for e in self.entries if e['cp'] == cp]
        elif query_str.upper().startswith("U+") and len(query_str) > 2:
            try:
                cp = int(query_str[2:], 16)
                return [e for e in self.entries if e['cp'] == cp]
            except ValueError:
                pass

        q_upper = query_str.upper()
        q_flat = re.sub(r'[^A-Z0-9]', '', q_upper)
        tokens = q_upper.split()

        results = []

        for entry in self.entries:
            name = entry['name']
            flat_name = entry['flat_name']
            score = 0

            if q_flat and q_flat in flat_name:
                score += 3.0
            elif all(re.search(r'\b' + re.escape(t), name) for t in tokens):
                score += 2.0

            if score > 0:
                if name.startswith(q_upper) or flat_name.startswith(q_flat):
                    score += 1.0
                score -= len(name) * 0.005
                results.append((score, entry))

        results.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in results[:limit]]


def show_action_menu(stdscr, curr_details):
    """Displays a modal palette with numbered shortcuts to copy properties."""
    options = [
        ("Character", curr_details['char']),
        ("U+CodePoint", curr_details['codepoint']),
        ("Hex Code", curr_details['hex']),
        ("HTML Entity", curr_details['html_hex']),
        ("CSS Escape", curr_details['css']),
        ("Python/JS Escape", curr_details['python_js']),
        ("UTF-8 Hex", curr_details['utf8']),
        ("Decimal", curr_details['decimal'])
    ]

    selected = 0
    curses.curs_set(0)

    while True:
        max_h, max_w = stdscr.getmaxyx()
        menu_w = min(54, max_w - 4)
        menu_h = len(options) + 4
        start_y = max(1, (max_h - menu_h) // 2)
        start_x = max(1, (max_w - menu_w) // 2)

        win = curses.newwin(menu_h, menu_w, start_y, start_x)
        win.border()
        title = f" Copy Format for {curr_details['char']} "
        
        try:
            win.addstr(0, max(1, (menu_w - len(title)) // 2), title[:menu_w - 2], curses.A_BOLD)
        except curses.error:
            pass

        for i, (label, val) in enumerate(options):
            num_str = f"[{i + 1}]"
            display_line = f" {num_str} {label:<18} ({val})"[:menu_w - 4]
            try:
                if i == selected:
                    win.addstr(2 + i, 2, display_line, curses.color_pair(1) | curses.A_BOLD)
                else:
                    win.addstr(2 + i, 2, display_line)
            except curses.error:
                pass

        hint = "[1-8] Select | [↑/↓] Move | [Enter] Copy | [ESC] Cancel"
        # Truncate hint so it doesn't collide with the window border corner
        safe_hint = hint[:menu_w - 4]
        try:
            win.addstr(menu_h - 1, max(1, (menu_w - len(safe_hint)) // 2), safe_hint, curses.A_DIM)
        except curses.error:
            pass

        win.refresh()

        ch = stdscr.getch()

        if ord('1') <= ch <= ord(str(len(options))):
            idx = ch - ord('1')
            copy_to_clipboard(options[idx][1])
            curses.curs_set(1)
            return f"Copied {options[idx][0]}!"
        elif ch in (curses.KEY_UP, 259):
            if selected > 0:
                selected -= 1
        elif ch in (curses.KEY_DOWN, 258):
            if selected < len(options) - 1:
                selected += 1
        elif ch in (10, 13):
            copy_to_clipboard(options[selected][1])
            curses.curs_set(1)
            return f"Copied {options[selected][0]}!"
        elif ch == 27:
            curses.curs_set(1)
            return ""


def main(stdscr):
    curses.curs_set(1)
    curses.use_default_colors()
    curses.init_pair(1, curses.COLOR_BLACK, curses.COLOR_CYAN)
    curses.init_pair(2, curses.COLOR_GREEN, -1)
    
    db = UnicodeDatabase()
    
    query = ""
    selected_idx = 0
    scroll_offset = 0
    status_msg = ""
    matches = db.search(query)

    while True:
        stdscr.erase()
        max_h, max_w = stdscr.getmaxyx()

        header_h = 3
        detail_h = 16
        list_h = max(3, max_h - header_h - detail_h - 2)

        # Header with Item Count
        count_str = f" [{selected_idx + 1}/{len(matches)}]" if matches else " [0/0]"
        title_line = "=== UNICODE CLI EXPLORER ===" + count_str
        stdscr.addstr(0, 0, title_line[:max_w - 1], curses.A_BOLD)
        stdscr.addstr(1, 0, f"Search: {query}")
        
        # Divider Line with Top Scroll Indicator
        divider_top = "─" * (max_w - 1)
        if scroll_offset > 0:
            indicator = " ▲ (More above) "
            ind_x = max(2, max_w - len(indicator) - 4)
            divider_top = divider_top[:ind_x] + indicator + divider_top[ind_x + len(indicator):]
        stdscr.addstr(2, 0, divider_top[:max_w - 1])

        # Adjust selection bounds
        if matches:
            selected_idx = max(0, min(selected_idx, len(matches) - 1))
            
            # Viewport Scroll adjustment
            if selected_idx < scroll_offset:
                scroll_offset = selected_idx
            elif selected_idx >= scroll_offset + list_h:
                scroll_offset = selected_idx - list_h + 1
        else:
            selected_idx = 0
            scroll_offset = 0

        # Render Visible Window Sliced from scroll_offset
        visible_matches = matches[scroll_offset : scroll_offset + list_h]
        for i, entry in enumerate(visible_matches):
            real_idx = scroll_offset + i
            line = f" {entry['char']}   {entry['name']:<40} U+{entry['hex']}"
            line = line[:max_w - 2]
            
            if real_idx == selected_idx:
                stdscr.addstr(3 + i, 0, line, curses.color_pair(1) | curses.A_BOLD)
            else:
                stdscr.addstr(3 + i, 0, line)

        div_y = 3 + list_h
        
        # Divider Line with Bottom Scroll Indicator
        divider_bot = "─" * (max_w - 1)
        if scroll_offset + list_h < len(matches):
            indicator = " ▼ (More below) "
            ind_x = max(2, max_w - len(indicator) - 4)
            divider_bot = divider_bot[:ind_x] + indicator + divider_bot[ind_x + len(indicator):]
        stdscr.addstr(div_y, 0, divider_bot[:max_w - 1])

        # Render Character Details Pane
        if matches:
            curr = db.get_details(matches[selected_idx])
            d_y = div_y + 1
            
            stdscr.addstr(d_y, 2, f"[{curr['char']}]", curses.A_BOLD)
            
            details = [
                ("Name", curr['name']),
                ("Code Point", curr['codepoint']),
                ("Hex Code", curr['hex']),
                ("Decimal", curr['decimal']),
                ("UTF-8", curr['utf8']),
                ("UTF-16", curr['utf16']),
                ("HTML", f"{curr['html_dec']}   {curr['html_hex']}"),
                ("CSS", curr['css']),
                ("Python/JS", curr['python_js']),
                ("Category", curr['category']),
                ("Bidi / Width", f"{curr['bidi']} / {curr['width']}")
            ]

            for idx, (label, val) in enumerate(details):
                if d_y + idx >= max_h - 2:
                    break
                row_str = f"  {label:<12}: {val}"[:max_w - 1]
                stdscr.addstr(d_y + idx, 8, row_str)

        footer_y = max_h - 2
        stdscr.addstr(footer_y, 0, "─" * (max_w - 1))
        
        hints = "[↑/↓/PgUp/PgDn] Scroll | [Enter] Copy Menu | [ESC] Clear | [Ctrl+C] Quit"
        stdscr.addstr(footer_y + 1, 0, hints[:max_w - 1], curses.A_DIM)

        if status_msg:
            stdscr.addstr(1, max(20, max_w - 30), f" {status_msg} ", curses.color_pair(2) | curses.A_BOLD)

        stdscr.move(1, 8 + len(query))
        stdscr.refresh()

        ch = stdscr.getch()

        if ch == 3:  # Ctrl+C
            break
        elif ch == 27:  # ESC Key
            query = ""
            selected_idx = 0
            scroll_offset = 0
            matches = db.search(query)
            status_msg = ""
        elif ch in (curses.KEY_UP, 259):
            if selected_idx > 0:
                selected_idx -= 1
        elif ch in (curses.KEY_DOWN, 258):
            if selected_idx < len(matches) - 1:
                selected_idx += 1
        elif ch in (curses.KEY_PPAGE, 339):  # Page Up
            selected_idx = max(0, selected_idx - list_h)
        elif ch in (curses.KEY_NPAGE, 338):  # Page Down
            selected_idx = min(len(matches) - 1, selected_idx + list_h)
        elif ch in (curses.KEY_HOME, 262):  # Home Key
            selected_idx = 0
        elif ch in (curses.KEY_END, 360):  # End Key
            selected_idx = max(0, len(matches) - 1)
        elif ch in (10, 13) and matches:  # Enter opens Menu
            curr = db.get_details(matches[selected_idx])
            result = show_action_menu(stdscr, curr)
            if result:
                status_msg = result
        elif ch in (curses.KEY_BACKSPACE, 127, 8):
            query = query[:-1]
            selected_idx = 0
            scroll_offset = 0
            matches = db.search(query)
            status_msg = ""
        elif 32 <= ch <= 126 or ch > 127:  # Character insertion
            query += chr(ch)
            selected_idx = 0
            scroll_offset = 0
            matches = db.search(query)
            status_msg = ""

if __name__ == "__main__":
    try:
        curses.wrapper(main)
    except KeyboardInterrupt:
        sys.exit(0)
