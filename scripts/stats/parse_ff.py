"""FF-Data 都道府県間流動表（国籍別・交通機関別）→ ダッシュボード用の行データ。単位：千人/年。"""
# 使い方: python3 -I scripts/stats/parse_ff.py <xlsxを置いたフォルダ> <出力 ff_flows.json>
# 入力: 国交省 FF-Data の {年}_Nationality_OD.xlsx と {年}_Transport_OD.xlsx（https://www.mlit.go.jp/sogoseisaku/soukou/sogoseisaku_soukou_fr_000023.html）
# 新しい年が公表されたら YEARS に加え、ダッシュボードの datasets/ff_flows を差し替える。
import openpyxl, json, sys, collections
ff = sys.argv[1]; out = sys.argv[2]
YEARS = [2024, 2023, 2019]  # 2024年版で県名の対応を作ってから古い年を読む
CODE2PREF = {}
MISS = set()
def load(path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    res = {}
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        new = rows[10][4] in ('北海道',) or rows[10][1] is None and rows[9][4] is None
        # 2024年版：コード8行目・名前9行目・県10行目・データ11行目〜（値は5列目〜）
        # 2023年以前：コード8行目・名前9行目・データ10行目〜（値は4列目〜）、県の行・列なし
        new = isinstance(rows[10][5], str)
        if new: ccode, cname, cpref, r0, c0 = rows[8], rows[9], rows[10], 11, 5
        else: ccode, cname, cpref, r0, c0 = rows[8], rows[9], None, 10, 4
        cols = []
        for j in range(c0, len(ccode)):
            c = ccode[j]
            if not isinstance(c, int): continue
            if c < 100: t = 'pref' if c != 99 else 'unknown'
            else: t = 'exit' if c not in (900, 999) else 'unknown'
            if new: CODE2PREF[c] = cpref[j]
            cols.append((j, t, cname[j], c))
        recs = []
        for r in rows[r0:]:
            c = r[2]
            if not isinstance(c, int): continue
            if c < 100: t = 'pref' if c != 99 else 'unknown'
            else: t = 'entry' if c not in (900, 999) else 'unknown'
            if new: CODE2PREF[c] = r[4]
            name = r[3]
            for j, ct, nm, cc in cols:
                v = r[j]
                if isinstance(v, (int, float)) and v > 0:
                    recs.append((t, name, c, ct, nm, cc, float(v)))
        res[ws.title] = recs
    return res
def prefkey(t, name, pref):
    return pref if t == 'pref' else name
rows = []
chk = {}
for y in YEARS:
    nat = load(f'{ff}/{y}_Nationality_OD.xlsx'); tr = load(f'{ff}/{y}_Transport_OD.xlsx')
    allr = nat['全国籍全機関']
    od = collections.defaultdict(float)
    def pf(c):
        if c not in CODE2PREF: MISS.add(c)
        return CODE2PREF.get(c, '?')
    for ot, on, oc, dt, dn, dc, v in allr:
        op, dp = pf(oc), pf(dc)
        if ot == 'unknown' or dt == 'unknown': 
            # 不明は県間に入れない（入込の合計には含める）
            pass
        o = op if ot == 'pref' else ('不明' if ot == 'unknown' else on)
        d = dp if dt == 'pref' else ('不明' if dt == 'unknown' else dn)
        oT = ot; dT = dt
        if oT == 'pref' and dT == 'pref' and o == d: continue  # 県内（北海道の地域間を含む）
        od[(oT, o, op if ot == 'entry' else '', dT, d, dp if dt == 'exit' else '')] += v
    for (oT, o, opf, dT, d, dpf), v in od.items():
        if oT == 'entry' and dT == 'exit': continue
        rows.append({'year': y, 'kind': 'od', 'o_type': oT, 'o': o, 'o_pref': opf, 'd_type': dT, 'd': d, 'd_pref': dpf, 'v': round(v, 3)})
    # 国籍別・交通機関別：都道府県への流入（同じ県から・出国港への流れを除く）
    for kind, book in (('nat', nat), ('mode', tr)):
        for title, recs in book.items():
            if title == '全国籍全機関': continue
            grp = title.lstrip('0123456789')
            acc = collections.defaultdict(float)
            for ot, on, oc, dt, dn, dc, v in recs:
                if dt != 'pref': continue
                op, dp = pf(oc), pf(dc)
                if ot == 'pref' and op == dp: continue
                acc[dp] += v
            for p, v in acc.items():
                rows.append({'year': y, 'kind': kind, 'pref': p, 'group': grp, 'v': round(v, 3)})
    # 検算：都道府県間（両方向）上位
    pair = collections.defaultdict(float)
    for (oT, o, opf, dT, d, dpf), v in od.items():
        if oT == 'pref' and dT == 'pref': pair[tuple(sorted((o, d)))] += v
    chk[y] = sorted(pair.items(), key=lambda x: -x[1])[:5]
json.dump(rows, open(out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print(len(rows), 'rows', 'missing codes', MISS)
for y, top in chk.items(): print(y, [(a + '-' + b, round(v / 10, 1)) for (a, b), v in top])
