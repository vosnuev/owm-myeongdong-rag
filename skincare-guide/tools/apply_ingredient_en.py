# -*- coding: utf-8 -*-
"""성분 상세 화면의 영어 줄(en_lines)을 easy 데이터와 appData에 넣는다."""
import json
import os

from ingredient_en_lines import EN_LINES

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EASY = os.path.join(BASE, 'content', 'easy.json')
HTML = os.path.join(BASE, 'public', 'index.html')


def apply_easy():
    data = json.load(open(EASY, encoding='utf-8'))
    for name, lines in EN_LINES.items():
        if name in data:
            data[name]['en_lines'] = lines
    json.dump(data, open(EASY, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return sorted(set(data) & set(EN_LINES))


def apply_html():
    src = open(HTML, encoding='utf-8').read()
    start = src.index('const appData = ') + len('const appData = ')
    end = src.index('\n', start)
    app = json.loads(src[start:end].rstrip().rstrip(';'))
    missing = []
    for name, meta in app['ingredients'].items():
        lines = EN_LINES.get(name)
        if not lines:
            missing.append(name)
            continue
        meta.setdefault('easy', {})['en_lines'] = lines
    body = json.dumps(app, ensure_ascii=False)
    open(HTML, 'w', encoding='utf-8').write(src[:start] + body + src[end:])
    return sorted(EN_LINES), missing


if __name__ == '__main__':
    print('easy:', apply_easy())
    have, missing = apply_html()
    print('html:', len(have), 'sections; missing:', missing)
