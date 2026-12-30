"""Page 1: Daily Bet Selector — Home Odds Portfolio"""
import streamlit as st
import pandas as pd
import os, sys
from datetime import date
from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import importlib
import systems.all_systems as _all_sys_mod
importlib.reload(_all_sys_mod)
from systems.all_systems import load_fixture_file, scan_all_systems, signals_to_dataframe, SYSTEM_DEFS, PAUSED_RULES

st.set_page_config(page_title="Daily Selector", page_icon="🎯", layout="wide")
import fts_theme as ui  # noqa: E402

ui.apply_theme()
G_PANEL, G_MID, G_ACCENT, G_TEST, G_BUF, G_LIVE = ui.SURFACE, ui.BORDER, ui.ACCENT, ui.AMBER, ui.AMBER, ui.GREEN
ui.hero("🎯", "Daily Selector", "Upload today's PreMatch file to generate qualifying selections for all 7 systems")
st.markdown(
    f'<div style="background:{G_PANEL};border:1px solid {G_MID};border-left:3px solid {G_ACCENT};'
    f'border-radius:6px;padding:12px 16px;margin-bottom:16px;font-size:0.85rem;color:#E6F4EC">'
    f'Upload today\'s <strong style="color:#fff">FTS Advanced PreMatch Excel</strong> file. '
    f'All 7 systems will be scanned using home odds bands with a <strong style="color:{G_ACCENT}">±10% buffer</strong>. '
    f'<strong style="color:{G_LIVE}">🟢 LIVE</strong> = Lay U1.5 & Lay O3.5 (bet these). '
    f'<strong style="color:{G_TEST}">🧪 TEST</strong> = 5 other systems (track only).'
    f'</div>',
    unsafe_allow_html=True
)

if PAUSED_RULES:
    _p = " · ".join(f"<strong>{k[0]}</strong> {k[1]} {k[2]:.2f}–{k[3]:.2f} (paused from {v})" for k, v in PAUSED_RULES.items())
    st.markdown(
        f'<div style="background:{G_PANEL};border:1px solid {G_MID};border-left:3px solid {G_TEST};'
        f'border-radius:6px;padding:10px 16px;margin-bottom:16px;font-size:0.85rem;color:#E6F4EC">'
        f'⏸ <strong style="color:{G_TEST}">Paused rules — excluded from daily selections:</strong> {_p}</div>',
        unsafe_allow_html=True)

uploaded = st.file_uploader("Upload FTS PreMatch file (Excel)", type=['xlsx','xls'])

if uploaded:
    with st.spinner("Running all 7 systems across home odds bands..."):
        try:
            tmp = f"/tmp/fixtures_{date.today()}.xlsx"
            with open(tmp, 'wb') as f:
                f.write(uploaded.read())
            fixtures = load_fixture_file(tmp)
            signals  = scan_all_systems(fixtures)
            df_all   = signals_to_dataframe(signals)
            fd       = fixtures['date'].dropna().iloc[0] if len(fixtures) else None
            date_str = fd.strftime('%A %d %B %Y') if fd is not None else str(date.today())
            date_file= fd.strftime('%Y%m%d') if fd is not None else str(date.today()).replace('-','')
        except Exception as e:
            st.error(f"Error loading file: {e}")
            st.stop()

    st.success(f"✅ {len(fixtures)} fixtures loaded — **{date_str}**")

    # ── KPI strip ──────────────────────────────────────────────────────────────
    live_sigs = [s for s in signals if s.live]
    test_sigs = [s for s in signals if not s.live]
    in_range  = [s for s in signals if not s.in_buffer]
    buffered  = [s for s in signals if s.in_buffer]

    from collections import Counter
    mc = Counter(s.system for s in signals)
    c1,c2,c3,c4,c5,c6,c7,c8 = st.columns(8)
    c1.metric("Total Selections", len(signals))
    c2.metric("🟢 LIVE",          len(live_sigs))
    c3.metric("🧪 TEST",          len(test_sigs))
    c4.metric("✅ In Range",       len(in_range))
    c5.metric("⚠️ Buffer Zone",   len(buffered))
    c6.metric("Lay U1.5",         mc.get("Lay U1.5", 0))
    c7.metric("Lay O3.5",         mc.get("Lay O3.5", 0))
    c8.metric("Back FHG O1.5",    mc.get("Back FHG O1.5", 0))
    st.divider()

    if df_all.empty:
        st.warning("⚠️ No qualifying selections found in today's fixtures.")
        lgs = sorted(fixtures['comp'].dropna().unique()) if 'comp' in fixtures.columns else []
        if lgs:
            st.markdown(f"**Leagues in file:** {', '.join(lgs)}")
    else:
        # ── Filters ────────────────────────────────────────────────────────────
        fc1, fc2, fc3 = st.columns(3)
        with fc1:
            sys_filter = st.multiselect("System", sorted(df_all['System'].unique()),
                                         default=sorted(df_all['System'].unique()))
        with fc2:
            status_filter = st.multiselect("Status", ["🟢 LIVE","🧪 TEST"],
                                            default=["🟢 LIVE","🧪 TEST"])
        with fc3:
            buf_filter = st.multiselect("Range Status", ["✅ In Range","⚠️ Check KO"],
                                         default=["✅ In Range","⚠️ Check KO"])

        show = df_all[
            df_all['System'].isin(sys_filter) &
            df_all['Status'].isin(status_filter) &
            df_all['In Buffer'].isin(buf_filter)
        ].copy()

        # ── LIVE bets first, then TEST ─────────────────────────────────────────
        live_df = show[show['_live']].copy()
        test_df = show[~show['_live']].copy()

        def style_table(df):
            # Build display dataframe with exact column order
            rows = []
            for _, row in df.iterrows():
                date_val = row.get('Date', '')
                try:
                    date_val = pd.to_datetime(date_val).strftime('%d/%m/%Y')
                except Exception:
                    pass
                status_raw = str(row.get('In Buffer', ''))
                status_val = '\u26a0\ufe0f Check KO' if '\u26a0' in status_raw else '\u2705 In Range'
                rows.append({
                    'Date':                 date_val,
                    'Time':                 str(row.get('Time', '')),
                    'Season':               str(row.get('Season', '')),
                    'League (Competition)': str(row.get('League', '')),
                    'Home Team':            str(row.get('Home', '')),
                    'Away Team':            str(row.get('Away', '')),
                    'Bet':                  str(row.get('Bet', '')),
                    'System':               str(row.get('System', '')),
                    'Rule Range':           str(row.get('Rule Range', '')),
                    'Home Odds':            float(row.get('Home Odds', 0)),
                    'Lay Odds':             float(row.get('Lay Odds', 0)),
                    'Status':               status_val,
                })
            d = pd.DataFrame(rows)
            if d.empty:
                return d.style

            def color_system(v):
                return ui.system_style(str(v))

            def color_status(v):
                s = str(v)
                if '\u2705' in s: return 'color:#2ecc71;font-weight:bold'
                if '\u26a0' in s: return 'color:#f39c12;font-weight:bold'
                return ''

            return (d.style
                    .format({'Home Odds': '{:.2f}', 'Lay Odds': '{:.2f}'})
                    .map(color_system, subset=pd.IndexSlice[:, ['System']])
                    .map(color_status, subset=pd.IndexSlice[:, ['Status']])
                    )

        if not live_df.empty:
            st.subheader("🟢 LIVE Bets — Place These")
            st.dataframe(style_table(live_df), use_container_width=True,
                         hide_index=True, height=min(600, 60+len(live_df)*35))

        if not test_df.empty:
            st.subheader("🧪 TEST Bets — Track Only (Do Not Place)")
            st.markdown(
                f'<div style="background:#2A2108;border:1px solid #6B5314;border-left:3px solid {G_TEST};'
                f'border-radius:6px;padding:10px 14px;margin-bottom:8px;color:#F5D58A;font-size:0.82rem">'
                f'These selections qualify for TEST systems. Record results for performance tracking — '
                f'<strong style="color:#fff">do not place real stakes.</strong></div>',
                unsafe_allow_html=True
            )
            st.dataframe(style_table(test_df), use_container_width=True,
                         hide_index=True, height=min(600, 60+len(test_df)*35))

        st.divider()

        # ── Excel export ───────────────────────────────────────────────────────
        def build_excel(df_live, df_test, date_label):
            wb = Workbook()
            ws = wb.active
            ws.title = "LIVE Bets"

            def solid(h): return PatternFill("solid", fgColor=h)
            def bdr():
                s = Side(style="thin", color="CCCCCC")
                return Border(top=s, bottom=s, left=s, right=s)

            NAV="0D2B12"; GRN="2ECC71"; BLU="F59E0B"
            AMB="F39C12"; WHT="FFFFFF"; ALT="F0FFF4"
            BUFF="FFF9E6"; GRN_T="155A1E"

            def write_sheet(ws, df_in, is_live):
                colour = "2ECC71" if is_live else "F59E0B"
                ws.merge_cells("A1:K1")
                ws["A1"].value = f"FTS Home Odds — {'LIVE' if is_live else 'TEST'} Bets — {date_label}"
                ws["A1"].font = Font(name="Arial", bold=True, size=13, color="FFFFFF")
                ws["A1"].fill = solid(NAV)
                ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
                ws.row_dimensions[1].height = 26

                headers = ["Date","Time","Season","League (Competition)","Home Team","Away Team","Bet","System",
                           "Rule Range","Home Odds","Lay Odds","Status"]
                for ci, h in enumerate(headers, 1):
                    c = ws.cell(2, ci)
                    c.value = h
                    c.font = Font(name="Arial", bold=True, size=10, color="FFFFFF")
                    c.fill = solid(colour if ci < 9 else NAV)
                    c.alignment = Alignment(horizontal="center", vertical="center")
                    c.border = bdr()
                ws.row_dimensions[2].height = 22

                # Build each row directly from df_in — no silent column drops
                for i, row in df_in.reset_index(drop=True).iterrows():
                    r = 3 + i
                    in_buf = '⚠️' in str(row.get('In Buffer', ''))
                    bg = BUFF if in_buf else (ALT if i%2==0 else WHT)
                    import pandas as _pd
                    date_val = row.get('Date','')
                    try:
                        date_val = _pd.to_datetime(date_val).strftime('%d/%m/%Y')
                    except: pass
                    vals = [date_val,
                            str(row.get('Time','')),
                            str(row.get('Season','')),
                            str(row.get('League','')),
                            str(row.get('Home','')),
                            str(row.get('Away','')),
                            str(row.get('Bet','')),
                            str(row.get('System','')),
                            str(row.get('Rule Range','')),
                            row.get('Home Odds',''),
                            row.get('Lay Odds',''),
                            '⚠️ Check KO' if in_buf else '✅ In Range']
                    for ci, v in enumerate(vals, 1):
                        cell = ws.cell(r, ci)
                        cell.value = v
                        cell.font = Font(name="Arial", size=10)
                        cell.fill = solid(bg)
                        # Left-align: League(4), Home(5), Away(6), System(8), Rule Range(9)
                        cell.alignment = Alignment(horizontal="left" if ci in [4,5,6,8,9] else "center",
                                                   vertical="center")
                        cell.border = bdr()
                    # Colour status cell (col 12)
                    sc = ws.cell(r, 12)
                    sc.font = Font(name="Arial", size=10, color=AMB if in_buf else GRN_T, bold=True)
                    ws.row_dimensions[r].height = 18

                widths = [13, 8, 12, 26, 22, 22, 16, 8, 18, 11, 11, 20]
                for i, w in enumerate(widths, 1):
                    ws.column_dimensions[get_column_letter(i)].width = w
                ws.freeze_panes = "A3"

            write_sheet(ws, df_live, is_live=True)
            if not df_test.empty:
                ws2 = wb.create_sheet("TEST Bets")
                write_sheet(ws2, df_test, is_live=False)

            buf = BytesIO()
            wb.save(buf)
            buf.seek(0)
            return buf.read()

        xl_bytes = build_excel(live_df, test_df, date_str)

        dl_col, info_col = st.columns([1, 3])
        with dl_col:
            st.download_button(
                "⬇️ Download Excel",
                xl_bytes,
                file_name=f"FTS_HomeOdds_{date_file}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                type="primary", use_container_width=True
            )
        with info_col:
            st.info("Excel contains separate LIVE and TEST sheets with colour coding. "
                    "Green rows = in range · Amber rows = buffer zone (recheck at KO).")

    # ── Rules reference ────────────────────────────────────────────────────────
    with st.expander("📖 System Rules Reference — All 7 Systems"):
        for sys in SYSTEM_DEFS:
            badge = f"🟢 LIVE" if sys["live"] else "🧪 TEST"
            st.markdown(f"**{sys['name']}** {badge} — {sys['bet_type']} `{sys['bet_label']}` · Lay/Back odds: 1.00–5.99 · Buffer: ±10%")
            rules_md = " | ".join(f"{r[0]} ({r[1]}–{r[2]})" + (" ⏸ PAUSED" if (sys["name"], r[0], float(r[1]), float(r[2])) in PAUSED_RULES else "") for r in sys["rules"])
            st.markdown(f"<small style='color:#8DB5A0'>{rules_md}</small>", unsafe_allow_html=True)
            st.markdown("")
