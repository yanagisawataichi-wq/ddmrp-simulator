import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime, timedelta

# --- ページ基本設定 ---
st.set_page_config(layout="wide", page_title="DDMRP Strategy Simulator")

# --- 1. セッション状態の管理 ---
if 'current_day_idx' not in st.session_state:
    st.session_state.current_day_idx = 0
if 'orders' not in st.session_state:
    st.session_state.orders = []
if 'paf_settings' not in st.session_state:
    st.session_state.paf_settings = []
if 'spikes' not in st.session_state: 
    st.session_state.spikes = {}
if 'confirmed_orders' not in st.session_state:
    st.session_state.confirmed_orders = {}
if 'selected_sku' not in st.session_state:
    st.session_state.selected_sku = "SKU-A" # 初期値

# --- 2. ダミーSKUマスタデータ ---
sku_master = {
    "SKU-A": {"name": "定番飲料 (Low LT)", "base_adu": 100, "lt": 30, "moq": 3000, "unit_price": 1000},
    "SKU-B": {"name": "輸入商材 (High LT)", "base_adu": 40, "lt": 120, "moq": 5000, "unit_price": 2500},
    "SKU-C": {"name": "高単価ガジェット", "base_adu": 15, "lt": 60, "moq": 500, "unit_price": 45000},
}

# --- 3. ナビゲーション（画面切り替え） ---
st.sidebar.title("🚀 DDMRP Navigator")
nav = st.sidebar.radio("機能メニュー", ["📋 SKU俯瞰リスト", "🔍 詳細シミュレーター"])

# --- 📋 SKU俯瞰リスト 画面 ---
if nav == "📋 SKU俯瞰リスト":
    st.header("📋 全社在庫マネジメント・俯瞰リスト")
    st.info("適正維持率（精度）や欠品リスクに基づいて、対応が必要なSKUを特定します。")
    
    # 一覧用のデータフレーム作成
    df_list = []
    for code, info in sku_master.items():
        # デモ用：SKU-Bだけアラートを出す演出
        status = "✅ 正常" if code != "SKU-B" else "🚨 要対応"
        df_list.append({
            "SKUコード": code,
            "商品名": info["name"],
            "ステータス": status,
            "ベースADU": info["base_adu"],
            "リードタイム": f"{info['lt']}日",
            "単価": f"￥{info['unit_price']:,}"
        })
    
    df = pd.DataFrame(df_list)
    
    # クリックで選択可能なテーブル
    event = st.dataframe(
        df, 
        use_container_width=True, 
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row"
    )

    if len(event.selection.rows) > 0:
        selected_row = event.selection.rows[0]
        st.session_state.selected_sku = df.iloc[selected_row]["SKUコード"]
        st.success(f"👉 **{st.session_state.selected_sku}** を選択しました。サイドバーのメニューを「🔍 詳細シミュレーター」に切り替えてください。")

# --- 🔍 詳細シミュレーター 画面 ---
elif nav == "🔍 詳細シミュレーター":
    selected_sku_info = sku_master[st.session_state.selected_sku]
    
    st.title(f"🔍 {st.session_state.selected_sku} 解析: {selected_sku_info['name']}")

    # --- サイドバー：設定（選択SKUの値を初期値にセット） ---
    st.sidebar.header("📊 ロジック設定")
    
    # ADU更新機能：session_stateに更新値がある場合はそれを使用
    default_adu = st.session_state.get('adu_updated', selected_sku_info["base_adu"])
    if 'adu_updated' in st.session_state:
        # 一度適用したら削除して、次回は通常のslider操作を可能にする
        del st.session_state['adu_updated']
    
    base_adu = st.sidebar.slider("ベースADU", 10, 500, int(default_adu))
    lt = st.sidebar.slider("リードタイム (日)", 10, 150, selected_sku_info["lt"])
    moq = st.sidebar.number_input("MOQ (最低発注数)", value=selected_sku_info["moq"], step=500)
    
    st.sidebar.header("📦 在庫設定")
    initial_stock = st.sidebar.number_input("初期在庫数量", value=12000, step=1000, help="シミュレーション開始時の在庫数量を設定します")

    st.sidebar.header("💴 財務設定")
    unit_price = st.sidebar.number_input("商品単価 (円/個)", value=selected_sku_info["unit_price"], step=100)
    holding_rate = st.sidebar.slider("年間保管費率 (%)", 5, 40, 20) / 100

    st.sidebar.header("💳 CCC 設定")
    dso = st.sidebar.slider("売上債権回転日数", 0, 120, 45)
    dpo = st.sidebar.slider("仕入債務回転日数", 0, 120, 30)

    if st.sidebar.button("データをリセット"):
        st.session_state.current_day_idx = 0
        st.session_state.orders = []
        st.session_state.paf_settings = []
        st.session_state.spikes = {}
        st.session_state.confirmed_orders = {}
        st.rerun()

    # --- 📅 期間設定とシミュレーション計算 ---
    START_DATE = datetime(2026, 4, 1)
    past_dates = [START_DATE - timedelta(days=i) for i in range(1, 31)][::-1]
    past_demand = [max(0, base_adu + np.random.normal(0, base_adu*0.2)) for _ in range(30)]
    past_on_hand_list = [initial_stock - sum(past_demand[:i]) for i in range(30)]
    future_dates = [START_DATE + timedelta(days=i) for i in range(180)]

    on_hand_levels = []
    net_flow_levels = []
    buffer_history = [] 
    temp_on_hand = past_on_hand_list[-1]
    
    current_idx_pre = st.session_state.current_day_idx
    today_date = future_dates[current_idx_pre].date()

    for i in range(180):
        d = future_dates[i].date()
        paf_multiplier = 1.0
        for paf in st.session_state.paf_settings:
            if paf['start'] <= d <= paf['end']:
                paf_multiplier = paf['multiplier']
                break
                
        # --- 動的LT（納品遅れによるLT延長の実装） ---
        dynamic_lt = lt
        max_delay_for_period = 0
        for idx, o in enumerate(st.session_state.orders):
            base_arrival = o['arrival_date'].date()
            dl = st.session_state.get(f"delay_{idx}", 0)
            if dl > 0:
                adj_arrival = base_arrival + timedelta(days=dl)
                # 過去の器まで膨張させないため、発注日と本日の遅い方を開始点とする
                effective_start = max(today_date, o['order_date'].date())
                if effective_start <= d < adj_arrival:
                    max_delay_for_period = max(max_delay_for_period, dl)
        dynamic_lt += max_delay_for_period
        
        daily_adu = base_adu * paf_multiplier
        red = daily_adu * dynamic_lt * 0.5
        yellow = red + (daily_adu * dynamic_lt)
        green = yellow + max(moq, red)
        buffer_history.append({'red': red, 'yellow': yellow, 'green': green, 'adu': daily_adu, 'dynamic_lt': dynamic_lt})
        
        arrival = sum([o['qty'] for idx, o in enumerate(st.session_state.orders) if (o['arrival_date'] + timedelta(days=st.session_state.get(f"delay_{idx}", 0))).date() == d])
        temp_on_hand += arrival
        
        actual_outflow = daily_adu + st.session_state.spikes.get(d, 0) + st.session_state.confirmed_orders.get(d, 0)
        temp_on_hand -= actual_outflow
        on_hand_levels.append(temp_on_hand)
        
        relevant_confirmed = sum([qty for s_date, qty in st.session_state.confirmed_orders.items() if d <= s_date <= d + timedelta(days=lt)])
        on_order = sum([o['qty'] for idx, o in enumerate(st.session_state.orders) if o['order_date'].date() <= d and (o['arrival_date'] + timedelta(days=st.session_state.get(f"delay_{idx}", 0))).date() > d])
        net_flow_levels.append(temp_on_hand + on_order - relevant_confirmed)

    # --- 📊 指標計算 ---
    current_idx = st.session_state.current_day_idx
    today = future_dates[current_idx]
    current_on_hand = on_hand_levels[current_idx]
    current_adu = buffer_history[current_idx]['adu']

    current_on_hand_history = on_hand_levels[:current_idx + 1]
    current_opportunity_loss = sum([abs(oh) for oh in current_on_hand_history if oh < 0]) * unit_price
    current_holding_cost = sum([max(0, oh) * unit_price * (holding_rate / 365) for oh in current_on_hand_history])
    total_loss = current_opportunity_loss + current_holding_cost

    yellow_days = sum([1 for i in range(current_idx + 1) if buffer_history[i]['red'] < on_hand_levels[i] <= buffer_history[i]['yellow']])
    accuracy_score = (yellow_days / (current_idx + 1)) * 100 if (current_idx + 1) > 0 else 0

    inventory_days = current_on_hand / current_adu if current_adu > 0 else 0
    current_ccc = inventory_days + dso - dpo
    avg_ccc = (np.mean(on_hand_levels) / base_adu) + dso - dpo

    # --- 🏢 サマリー表示 ---
    st.markdown(f"### 🏢 **{st.session_state.selected_sku}** マネジメント・サマリー")
    s1, s2, s3, s4 = st.columns(4)
    s1.metric("適正維持率", f"{accuracy_score:.1f} %")
    s2.metric("在庫回転日数 (DIO)", f"{inventory_days:.1f} 日")
    s3.metric("全社平均CCC予測", f"{avg_ccc:.1f} 日")
    # --- 🔍 事前計算：将来の欠品リスク分析 ---
    stockout_periods = []
    current_so_start = None
    total_lost_opportunity = 0
    missed_sales_in_period = 0
    
    for i in range(current_idx + 1, len(future_dates)):
        if on_hand_levels[i] < 0:
            if current_so_start is None:
                current_so_start = future_dates[i]
            
            # 欠品で満たせなかった需要分を機会損失として加算
            d = future_dates[i].date()
            base_demand = buffer_history[i]['adu']
            # Spikeや確定受注を含めたトータル需要のうち、マイナス分を捉える簡易ロジック
            daily_miss = min(base_demand, abs(on_hand_levels[i]))
            missed_sales_in_period += daily_miss
            
        else:
            if current_so_start is not None:
                stockout_periods.append({
                    'start': current_so_start,
                    'end': future_dates[i-1],
                    'loss': missed_sales_in_period * unit_price
                })
                total_lost_opportunity += missed_sales_in_period * unit_price
                current_so_start = None
                missed_sales_in_period = 0
                
    if current_so_start is not None:
        stockout_periods.append({
            'start': current_so_start,
            'end': future_dates[-1],
            'loss': missed_sales_in_period * unit_price
        })
        total_lost_opportunity += missed_sales_in_period * unit_price

    # --- 📈 グラフ描画 & 入庫予定パネル ---
    c_graph, c_side = st.columns([4, 1])
    
    with c_graph:
        fig = go.Figure()

        # 欠品危険期間の赤色ハイライト
        for so in stockout_periods:
            fig.add_vrect(
                x0=so['start'], x1=so['end'],
                fillcolor="red", opacity=0.15,
                layer="below", line_width=0,
                annotation_text="⚠️欠品", annotation_position="top left",
                annotation_font_color="red"
            )

        fig.add_trace(go.Scatter(x=future_dates, y=[b['green'] for b in buffer_history], line=dict(width=0), showlegend=False))
        fig.add_trace(go.Scatter(x=future_dates, y=[b['yellow'] for b in buffer_history], fill='tonexty', fillcolor='rgba(0, 255, 0, 0.1)', line=dict(width=0), name="Green Zone"))
        fig.add_trace(go.Scatter(x=future_dates, y=[b['red'] for b in buffer_history], fill='tonexty', fillcolor='rgba(255, 165, 0, 0.1)', line=dict(width=0), name="Yellow Zone"))
        fig.add_trace(go.Scatter(x=future_dates, y=[0]*180, fill='tonexty', fillcolor='rgba(255, 0, 0, 0.1)', line=dict(width=0), name="Red Zone"))

        fig.add_trace(go.Scatter(x=past_dates, y=past_on_hand_list, name="過去在庫実績", line=dict(color='gray', width=2)))
        fig.add_trace(go.Scatter(x=future_dates, y=on_hand_levels, name="予測在庫（将来）", line=dict(color='lightgrey', dash='dot')))
        fig.add_trace(go.Scatter(x=future_dates[:current_idx+1], y=on_hand_levels[:current_idx+1], name="実在庫（確定）", line=dict(color='black', width=4)))
        
        # ネットフローのホバーテキストを準備
        nf_hover_texts = []
        for i in range(current_idx + 1):
            d_day = future_dates[i].date()
            relevant_conf = sum([qty for s_date, qty in st.session_state.confirmed_orders.items() if d_day <= s_date <= d_day + timedelta(days=lt)])
            on_ord = sum([o['qty'] for idx, o in enumerate(st.session_state.orders) if o['order_date'].date() <= d_day and (o['arrival_date'] + timedelta(days=st.session_state.get(f"delay_{idx}", 0))).date() > d_day])
            detail = []
            if on_ord > 0:
                detail.append(f"📦 入荷待ち: +{on_ord:,}個")
            if relevant_conf > 0:
                detail.append(f"📉 LT内確定受注: -{relevant_conf:,}個")
            if detail:
                nf_hover_texts.append(f"ネットフロー: {int(net_flow_levels[i]):,}<br>--- 実在庫との差分 ---<br>" + "<br>".join(detail))
            else:
                nf_hover_texts.append(f"ネットフロー: {int(net_flow_levels[i]):,}<br>（実在庫と一致）")

        # 確定受注と特大出荷のマーカーを先に描画
        conf_days = [d for d, val in st.session_state.confirmed_orders.items() if val > 0]
        if conf_days:
            fig.add_trace(go.Scatter(x=[datetime.combine(d, datetime.min.time()) for d in conf_days], 
                                     y=[on_hand_levels[future_dates.index(datetime.combine(d, datetime.min.time()))] for d in conf_days],
                                     mode='markers', marker=dict(symbol='diamond', size=12, color='royalblue'), name="確定受注"))

        spike_days = [d for d, val in st.session_state.spikes.items() if val > 0]
        if spike_days:
            fig.add_trace(go.Scatter(x=[datetime.combine(d, datetime.min.time()) for d in spike_days], 
                                     y=[on_hand_levels[future_dates.index(datetime.combine(d, datetime.min.time()))] for d in spike_days],
                                     mode='markers', marker=dict(symbol='star', size=12, color='orangered'), name="特大出荷"))

        # ネットフローを最前面に太い線で描画
        fig.add_trace(go.Scatter(
            x=future_dates[:current_idx+1], 
            y=net_flow_levels[:current_idx+1], 
            name="ネットフロー", 
            line=dict(color='royalblue', width=4, dash='dash'),
            text=nf_hover_texts,
            hovertemplate="%{text}<extra></extra>"
        ))

        fig.add_vline(x=today, line_width=2, line_dash="dash", line_color="red")
        
        # 器（バッファ）が画面に大きく表示されるよう、Y軸の最大表示範囲をグリーンゾーン＋αで動的調整
        max_y_display = buffer_history[current_idx]['green'] * 1.5
        # ただし過去最大在庫などのスパイクがあればそちらを優先
        max_y_display = max(max_y_display, max(past_on_hand_list) * 1.1)

        fig.update_layout(
            xaxis=dict(dtick="M1", tickformat="%Y/%m"),
            yaxis=dict(range=[0, max_y_display]), 
            hovermode="x unified", height=500
        )
        st.plotly_chart(fig, use_container_width=True)

    with c_side:
        st.markdown("<h4 style='margin-bottom:0px;'>🚚 直近の入庫予定</h4>", unsafe_allow_html=True)
        if not st.session_state.orders:
            st.info("現在、発注残はありません。")
        else:
            for idx, o in enumerate(st.session_state.orders):
                delay_key = f"delay_{idx}"
                base_arrival = o['arrival_date'].date()
                current_delay = st.session_state.get(delay_key, 0)
                adj_arrival = base_arrival + timedelta(days=current_delay)
                
                st.markdown(f"<div style='font-size:0.9em; padding-top:10px;'><b>📦 {o['qty']:,}個</b> <span style='color:gray;'>(発注:{o['order_date'].strftime('%m/%d')})</span><br/>🗓️ 予定: <span style='color:gray;'>{base_arrival.strftime('%m/%d')}</span> ➔ <b>{adj_arrival.strftime('%m/%d')}</b></div>", unsafe_allow_html=True)
                st.slider(f"遅延(日)", min_value=-7, max_value=7, value=current_delay, step=1, key=delay_key, label_visibility="collapsed")
                st.markdown("<hr style='margin: 0.5em 0px;'/>", unsafe_allow_html=True)

    # --- 7. 下部パネル（3つの役割別タブ） ---
    st.divider()
    tab_logistics, tab_marketing, tab_executive = st.tabs([
        "🚛 物流・現場マネジメント", 
        "🎯 マーケティング戦略", 
        "📊 経営エグゼクティブ・ビュー"
    ])

    # --- タブ1：物流・現場マネジメント ---
    with tab_logistics:
        c1, c2, c3 = st.columns(3)
        with c1:
            st.write(f"### 📅 日付操作")
            ca, cb = st.columns(2)
            if ca.button("▶ 1日進める", key="logi_1d"):
                st.session_state.current_day_idx = min(st.session_state.current_day_idx + 1, 179)
                st.rerun()
            if cb.button("⏩ 10日進める", key="logi_10d"):
                st.session_state.current_day_idx = min(st.session_state.current_day_idx + 10, 179)
                st.rerun()
            st.divider()
            st.write("📝 **確定受注の登録**")
            conf_qty = st.number_input("受注数量", value=5000, step=1000, key="logi_conf_qty")
            if st.button("🔵 30日後の出荷を確定させる", key="logi_conf_btn"):
                target_date = today.date() + timedelta(days=30)
                st.session_state.confirmed_orders[target_date] = conf_qty
                st.rerun()

        with c2:
            st.write("### 📈 現場アラート")
            st.metric("適正維持率", f"{accuracy_score:.1f} %")
            st.write(f"🏠 保管費用: ￥{int(current_holding_cost):,}")
            st.write(f"📉 機会損失: ￥{int(current_opportunity_loss):,}")
            if st.button("🚨 今日だけ突発出荷が発生！", key="logi_spike"):
                st.session_state.spikes[today.date()] = base_adu * 5
                st.rerun()
            
            st.divider()
            st.write("### 📊 ADU実績分析")
            
            # 過去30日の出荷実績からADU算出
            total_past_demand = sum(past_demand)
            calculated_adu = total_past_demand / len(past_demand)
            
            # 現在のバッファサイズを表示
            current_buffer = buffer_history[current_idx]
            
            col_adu1, col_adu2 = st.columns(2)
            with col_adu1:
                st.metric("現在設定ADU", f"{base_adu:.0f} 個/日")
                st.metric("過去30日算出ADU", f"{calculated_adu:.0f} 個/日", 
                         delta=f"{calculated_adu - base_adu:+.0f} 個/日")
            
            with col_adu2:
                st.metric("現在の赤ゾーン", f"{current_buffer['red']:.0f} 個")
                st.metric("現在の黄ゾーン", f"{current_buffer['yellow']:.0f} 個")
                st.metric("現在の緑ゾーン", f"{current_buffer['green']:.0f} 個")
            
            # 計算の内訳を表示
            with st.expander("📋 ADU算出の詳細", expanded=False):
                st.write(f"**過去30日の出荷実績合計:** {total_past_demand:.0f} 個")
                st.write(f"**算出方法:** {total_past_demand:.0f} ÷ 30日 = {calculated_adu:.1f} 個/日")
                st.write("※この値は過去データから自動計算された平均需要です")
            
            if abs(calculated_adu - base_adu) > base_adu * 0.1:  # 10%以上の差がある場合
                st.warning(f"⚠️ 実績ADUと設定ADUに{abs(calculated_adu - base_adu):.0f}個/日の差があります")
            
            if st.button("🔄 実績ADUを現在設定に反映", key="logi_update_adu", 
                        help="過去30日の実績平均をベースADUに設定し、バッファを再計算します"):
                # サイドバーのsliderを更新するため、session_stateを使用
                st.session_state['adu_updated'] = calculated_adu
                st.success(f"✅ ADUを {base_adu:.0f} → {calculated_adu:.0f} に更新します")
                st.rerun()

        with c3:
            st.write("### 🚚 発注実行")
            current_nf = net_flow_levels[current_idx]
            
            # --- PAF適用: 今日からLT期間内の最大バッファーサイズを取得 ---
            horizon_end_idx = min(current_idx + lt, len(future_dates) - 1)
            lt_buffer_slice = buffer_history[current_idx : horizon_end_idx + 1]
            max_green = max([b['green'] for b in lt_buffer_slice])
            max_yellow = max([b['yellow'] for b in lt_buffer_slice])
            
            suggested_qty = max(int(max_green - current_nf), moq)
            
            if current_nf > max_green:
                recovery_days = 0
                for i in range(current_idx + 1, len(future_dates)):
                    if net_flow_levels[i] <= max_green:
                        recovery_days = i - current_idx
                        break
                if recovery_days > 0:
                    st.success(f"🍃 在庫適正化フェーズ：自然減により {recovery_days} 日後にグリーンゾーンに復帰予定")
                else:
                    st.success(f"🍃 在庫適正化フェーズ：当面の間、グリーンゾーン復帰の見込みなし")
            elif current_nf <= max_yellow:
                st.error(f"⚠️ システム推奨発注時期です")
                if st.button(f"💰 推奨量({suggested_qty:,}個)を発注", key="logi_order_rec"):
                    st.session_state.orders.append({"qty": suggested_qty, "order_date": today, "arrival_date": today + timedelta(days=lt)})
                    st.rerun()
            else:
                st.success("✅ ネットフロー適正（補充不要）")

            
            st.divider()
            st.write("🛠️ **手動・緊急発注**")
            manual_qty = st.number_input("数量を入力", value=int(moq), step=500, key="logi_manual_qty")
            if st.button("🚀 任意の内容で今すぐ発注", key="logi_order_manual"):
                st.session_state.orders.append({"qty": manual_qty, "order_date": today, "arrival_date": today + timedelta(days=lt)})
                st.rerun()

    # --- タブ2：マーケティング戦略 ---
    with tab_marketing:
        if total_lost_opportunity > 0:
            st.markdown(f"""
            <div style="background-color: #ffe6e6; border-left: 5px solid #ff4b4b; padding: 15px; border-radius: 5px; margin-bottom: 20px;">
                <h3 style="color: #ff4b4b; margin-top: 0;">⚠️ 機会損失 発生警告</h3>
                <p style="font-size: 1.1em; margin-bottom: 0;">このままの在庫推移だと、将来的に商品が不足し <b>￥{int(total_lost_opportunity):,}</b> の売上チャンスを逃す予測です。</p>
            </div>
            """, unsafe_allow_html=True)

        m1, m2 = st.columns([1, 1])
        with m1:
            st.markdown("""
            <div style="background-color: white; padding: 20px; border-radius: 10px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); margin-bottom: 20px;">
                <h4 style="margin-top: 0; color: #1f77b4;">📺 需要底上げ設定 (PAF)</h4>
            </div>
            """, unsafe_allow_html=True)
            
            p_start = st.date_input("開始日", value=today.date() + timedelta(days=30), key="mkt_start")
            p_end = st.date_input("終了日", value=today.date() + timedelta(days=60), key="mkt_end")
            p_rate = st.slider("底上げ率 (%)", 0, 200, 30, key="mkt_rate")
            if st.button("📢 予約反映", key="mkt_paf_btn"):
                st.session_state.paf_settings.append({'start': p_start, 'end': p_end, 'multiplier': 1 + (p_rate/100)})
                st.rerun()

            # 進行中のキャンペーン進捗バー
            active_pafs = [p for p in st.session_state.paf_settings if p['start'] <= today.date() <= p['end']]
            if active_pafs:
                st.markdown("<hr style='margin: 15px 0;'/>", unsafe_allow_html=True)
                st.markdown("<b>📈 進行中のキャンペーン進捗</b>", unsafe_allow_html=True)
                for p in active_pafs:
                    total_days = (p['end'] - p['start']).days + 1
                    passed_days = (today.date() - p['start']).days + 1
                    progress_pct = max(0.0, min(1.0, passed_days / total_days))
                    
                    st.markdown(f"<span style='font-size:0.9em;'>期間: {p['start'].strftime('%m/%d')} ～ {p['end'].strftime('%m/%d')} (ベース比 {int((p['multiplier']-1)*100)}% UP)</span>", unsafe_allow_html=True)
                    st.progress(progress_pct)
                    st.markdown(f"<div style='text-align: right; font-size:0.8em; color:gray;'>残り {(total_days - passed_days)} 日</div>", unsafe_allow_html=True)

        with m2:
            st.markdown("""
            <div style="background-color: white; padding: 20px; border-radius: 10px; box-shadow: 0 4px 6px rgba(0,0,0,0.1); margin-bottom: 20px;">
                <h4 style="margin-top: 0; color: #2ca02c;">🎯 予測 vs 実績（累積）</h4>
            </div>
            """, unsafe_allow_html=True)
            
            actual_total = sum([base_adu + st.session_state.spikes.get(future_dates[i].date(), 0) + st.session_state.confirmed_orders.get(future_dates[i].date(), 0) for i in range(current_idx + 1)])
            planned_total = sum([b['adu'] for b in buffer_history[:current_idx + 1]])
            
            st.metric("実績出荷累計", f"{int(actual_total):,} 個", f"対計画 {int(actual_total - planned_total):,}")

    # --- タブ3：経営エグゼクティブ・ビュー ---
    with tab_executive:
        e1, e2 = st.columns(2)
        with e1:
            st.write("### 💳 財務効率指標 (CCC)")
            st.metric("本日のCCC", f"{current_ccc:.1f} 日", delta=f"{current_ccc - 75:.1f} 日 (対開始時)", delta_color="inverse")
            st.metric("期間平均CCC予測", f"{avg_ccc:.1f} 日")
            
        with e2:
            st.write("### 💰 キャッシュアウト予想")
            total_order_val = sum([o['qty'] for o in st.session_state.orders]) * unit_price
            st.metric("累計確定発注金額", f"￥{total_order_val:,}")
            
            future_expected_qty = 0
            for i in range(current_idx, 180):
                h_end = min(i + lt, len(future_dates) - 1)
                m_yellow = max([b['yellow'] for b in buffer_history[i:h_end+1]])
                m_green = max([b['green'] for b in buffer_history[i:h_end+1]])
                if net_flow_levels[i] <= m_yellow:
                    future_expected_qty += max(0, m_green - net_flow_levels[i])
                    
            st.metric("今後180日の想定支払額", f"￥{int(future_expected_qty * unit_price):,}")