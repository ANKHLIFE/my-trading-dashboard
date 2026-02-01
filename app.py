%%writefile app.py
import streamlit as st
import pandas as pd
import plotly.express as px

st.set_page_config(page_title="專業交易診斷 v18", layout="wide")

def safe_read(file):
    try:
        df = pd.read_csv(file, encoding='utf-8')
    except:
        file.seek(0)
        df = pd.read_csv(file, encoding='cp950')
    df.columns = df.columns.str.strip()
    return df

def to_num(series):
    return pd.to_numeric(series.astype(str).str.replace('[^0-9.-]', '', regex=True), errors='coerce').fillna(0)

st.title("🛡️ 專業期貨交易診斷系統")

f1 = st.sidebar.file_uploader("1. 資金餘額 (CSV)", type="csv")
f2 = st.sidebar.file_uploader("2. 交易明細 (CSV)", type="csv")

if f1 and f2:
    try:
        db, dt = safe_read(f1), safe_read(f2)
        dt['Profit'] = to_num(dt['Profit'])
        db['Total Net'] = to_num(db['Total Net'])
        db['Date'] = pd.to_datetime(db['Date'], errors='coerce')
        dt['Sell Date'] = pd.to_datetime(dt['Sell Date'], errors='coerce')
        dt['Buy Date'] = pd.to_datetime(dt['Buy Date'], errors='coerce')
        dt = dt.dropna(subset=['Underlying', 'Profit'])
        
        dt['Type'] = dt['Underlying'].apply(lambda x: '程式交易' if '小台' in str(x) else '手動交易')
        dt['Month'] = dt['Sell Date'].dt.strftime('%Y-%m')
        dt['Hold_Days'] = (dt['Sell Date'] - dt['Buy Date']).dt.days.fillna(0)

        # --- 側邊欄篩選 ---
        st.sidebar.markdown("---")
        a_list = ["全部標的"] + sorted(dt['Underlying'].unique().tolist())
        sel_a = st.sidebar.selectbox("商品標的篩選", a_list)
        
        m_list = ["全部月份"] + sorted(dt['Month'].dropna().unique().tolist(), reverse=True)
        sel_m = st.sidebar.selectbox("交易月份篩選", m_list)

        df_f = dt.copy()
        if sel_a != "全部標的": df_f = df_f[df_f['Underlying'] == sel_a]
        if sel_m != "全部月份": df_f = df_f[df_f['Month'] == sel_m]

        t1, t2 = st.tabs(["🏠 核心績效概覽", "🔍 深度行為診斷"])

        with t1:
            # 1. 資產水位卡
            db_s = db.dropna(subset=['Total Net', 'Date']).sort_values('Date')
            if not db_s.empty:
                curr, prev = db_s.iloc[-1]['Total Net'], db_s.iloc[-2]['Total Net'] if len(db_s)>1 else db_s.iloc[-1]['Total Net']
                st.metric("💰 目前帳戶總資產", f"${curr:,.0f}", f"{curr-prev:,.0f}")
            
            # 2. 排行榜 (格式化：千分位 + 無小數)
            st.markdown("---")
            st.subheader(f"🏆 損益排行榜 ({sel_m} / {sel_a})")
            pnl_grp = df_f.groupby('Underlying')['Profit'].sum().sort_values(ascending=False).reset_index()
            
            # 格式化函數
            def fmt_currency(val):
                return f"{int(round(val)):,}"

            c1, c2 = st.columns(2)
            with c1:
                st.success("🟢 獲利前五名")
                top5 = pnl_grp.head(5).copy()
                top5['Profit'] = top5['Profit'].apply(fmt_currency)
                st.table(top5.rename(columns={'Underlying':'商品', 'Profit':'累積損益'}))
            with c2:
                st.error("🔴 虧損前五名")
                bot5 = pnl_grp.tail(5).sort_values('Profit').copy()
                bot5['Profit'] = bot5['Profit'].apply(fmt_currency)
                st.table(bot5.rename(columns={'Underlying':'商品', 'Profit':'累積損益'}))

            # 3. 類型對比 (修復表格索引問題)
            st.markdown("---")
            st.subheader("📊 程式 vs 手動效能對比")
            
            # 建立統計表
            st_type = df_f.groupby('Type')['Profit'].agg(總損益='sum', 交易次數='count').reset_index()
            # 計算勝率
            wins = df_f[df_f['Profit'] > 0].groupby('Type').size().reset_index(name='wins')
            st_type = st_type.merge(wins, on='Type', how='left').fillna(0)
            st_type['勝率'] = (st_type['wins'] / st_type['交易次數'] * 100).round(1).astype(str) + '%'
            
            # 圓餅圖數據
            fig_p = px.pie(st_type, values=st_type['總損益'].abs(), names='Type', hole=0.4,
                           color_discrete_map={'程式交易':'#00CC96', '手動交易':'#EF553B'})
            
            # 格式化表格數字
            disp_type = st_type.copy()
            disp_type['總損益'] = disp_type['總損益'].apply(fmt_currency)
            
            col_chart, col_table = st.columns([1, 2])
            with col_chart:
                st.plotly_chart(fig_p, use_container_width=True)
            with col_table:
                st.write(" ")
                st.table(disp_type[['Type', '總損益', '交易次數', '勝率']])

        with t2:
            st.subheader("🧬 交易品質分析")
            w_avg = df_f[df_f['Profit']>0]['Profit'].mean() if not df_f[df_f['Profit']>0].empty else 0
            l_avg = df_f[df_f['Profit']<=0]['Profit'].mean() if not df_f[df_f['Profit']<=0].empty else 0
            rr = abs(w_avg/l_avg) if l_avg != 0 else 0
            
            m1, m2, m3 = st.columns(3)
            m1.metric("平均獲利", f"${w_avg:,.0f}")
            m2.metric("平均虧損", f"${l_avg:,.0f}")
            m3.metric("風報比", f"{rr:.2f}")

            st.markdown("---")
            st.plotly_chart(px.scatter(df_f, x='Hold_Days', y='Profit', color='Type', size=df_f['Profit'].abs()+1, 
                                       hover_name='Underlying', title="持倉天數 vs 損益",
                                       color_discrete_map={'程式交易':'#00CC96', '手動交易':'#EF553B'}), use_container_width=True)
            
            st.markdown("---")
            df_f = df_f.sort_values('Sell Date')
            df_f['Cum'] = df_f.groupby('Type')['Profit'].cumsum()
            st.plotly_chart(px.line(df_f, x='Sell Date', y='Cum', color='Type', title="分類累計成長曲線",
                                    color_discrete_map={'程式交易':'#00CC96', '手動交易':'#EF553B'}), use_container_width=True)

    except Exception as e:
        st.error(f"⚠️ 診斷出錯: {e}")
else:
    st.info("👈 請從左側邊欄上傳您的 CSV 檔案。")
