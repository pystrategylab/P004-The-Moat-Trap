import streamlit as st
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import pydeck as pdk 
from mesa import Agent, Model
from mesa.time import RandomActivation
from mesa.space import MultiGrid
from mesa.datacollection import DataCollector
import time

# --- 绘图风格设置 ---
plt.rcParams['font.sans-serif'] = ['SimHei', 'Arial']
plt.rcParams['axes.unicode_minus'] = False

# ==========================================
# 1. Agent 定义
# ==========================================

class TerrainAgent(Agent):
    def __init__(self, pos, model, terrain_type):
        super().__init__(pos, model)
        self.pos = pos
        self.terrain_type = terrain_type 

class FortAgent(Agent):
    def __init__(self, pos, model):
        super().__init__(pos, model)
        self.defense = 100 

class MobileUnit(Agent):
    def __init__(self, unique_id, model, team, reaction_speed=1.0):
        super().__init__(unique_id, model)
        self.team = team 
        self.active = True
        self.reaction_speed = reaction_speed

    def get_dist(self, pos1, pos2):
        return ((pos1[0] - pos2[0])**2 + (pos1[1] - pos2[1])**2)**0.5

    def step(self):
        if not self.active: return
        if self.team == 'Blue':
            if self.random.random() > self.reaction_speed: return 
            self.blue_tactics()
        elif self.team == 'Red':
            # 红方逻辑包含地形阻力判断
            contents = self.model.grid.get_cell_list_contents([self.pos])
            terrain = next((a for a in contents if isinstance(a, TerrainAgent)), None)
            if terrain and terrain.terrain_type == 'Forest':
                if self.random.random() < self.model.forest_density: return 
            self.red_tactics()

    def blue_tactics(self):
        """ 🔵 蓝方战术 v3.0：修复'被草地卡住'的 Bug """
        all_red = [a for a in self.model.schedule.agents if isinstance(a, MobileUnit) and a.team == 'Red' and a.active]
        
        if all_red:
            target = min(all_red, key=lambda r: self.get_dist(self.pos, r.pos))
            if self.get_dist(self.pos, target.pos) <= 1.5:
                target.active = False; self.active = False
                self.model.grid.remove_agent(target); self.model.grid.remove_agent(self)
            else:
                self.move_towards(target.pos)
        else:
            # 战略集结：向缺口集结
            rally_point = (self.model.grid.width - 5, 2)
            if self.get_dist(self.pos, rally_point) > 1:
                self.move_towards(rally_point)

    def move_towards(self, target_pos):
        """ 🛠️ 关键修复：允许踩在草地上，只避开墙和坦克 """
        possible_steps = self.model.grid.get_neighborhood(self.pos, moore=True, include_center=False)
        valid_steps = []
        
        for step in possible_steps:
            # 获取目标格子的所有内容
            contents = self.model.grid.get_cell_list_contents([step])
            # 检查是否有阻挡物 (堡垒 或 其他移动单位)
            is_blocked = any(isinstance(a, (FortAgent, MobileUnit)) for a in contents)
            
            # 只有在没有阻挡物的情况下，才认为是可以走的
            if not is_blocked:
                valid_steps.append(step)
        
        if valid_steps:
            # 贪婪算法：选择离目标最近的一步
            best_step = min(valid_steps, key=lambda s: self.get_dist(s, target_pos))
            self.model.grid.move_agent(self, best_step)
            
    def red_tactics(self):
        """ 🔴 红方核心战术逻辑 """
        # 1. 胜利判定逻辑升级
        if self.pos[0] >= self.model.grid.width - 2:
            # 🔴 红方到达终点
            self.model.red_escape_count += 1 # 计数器 +1
            
            # 移除该单位 (模拟它已经渗透到后方市场)
            self.active = False
            self.model.grid.remove_agent(self)
            self.model.schedule.remove(self) # 必须从调度器中移除，否则下一回合还会报错
            
            # ⚖️ 阈值检查：只有跑掉的数量超过阈值，才判定失败
            if self.model.red_escape_count >= self.model.collapse_threshold:
                self.model.game_over = True
                self.model.winner = "Red"
            return

        # 2. 战术目标设定
        target_x = self.model.grid.width
        
        if self.model.strategy.startswith("Blitzkrieg"):
            # ⚡️ 闪电战: 目标阿登缺口 (Y=2)
            target_y = 2 
            y_weight = 0.8 
        else:
            # 🛡️ 正面进攻: 走直线
            target_y = self.pos[1]
            y_weight = 0.1 

        # 3. 寻路计算
        possible_steps = self.model.grid.get_neighborhood(self.pos, moore=False, include_center=False)
        best_step = self.pos
        min_dist = 9999 
        
        for step in possible_steps:
            contents = self.model.grid.get_cell_list_contents([step])
            has_fort = any(isinstance(a, FortAgent) for a in contents)
            
            if self.model.strategy.startswith("Blitzkrieg") and has_fort:
                continue 
            
            # 计算距离
            dist = abs(step[0] - target_x) + abs(step[1] - target_y) * y_weight
            
            if dist < min_dist:
                min_dist = dist
                best_step = step
        
        # 4. 移动执行
        if best_step != self.pos:
            target_contents = self.model.grid.get_cell_list_contents([best_step])
            target_has_fort = any(isinstance(a, FortAgent) for a in target_contents)
            
            if target_has_fort:
                pass 
            else:
                self.model.grid.move_agent(self, best_step)

   

# ==========================================
# 2. 模型核心
# ==========================================

class MaginotModel(Model):
    # ✅ 修复: 参数名统一改为 total_units
    def __init__(self, width=20, height=20, moat_investment=0.8, strategy="Frontal",
                 forest_density=0.3, reaction_speed=0.5, total_units=40,collapse_threshold=3):
        super().__init__()
        self.grid = MultiGrid(width, height, torus=False)
        self.schedule = RandomActivation(self)
        self.collapse_threshold = collapse_threshold # 设定崩溃阈值 (比如允许跑掉 3 个)
        self.red_escape_count = 0 # 🆕 记录已经跑掉的红军数量
        
        # ✅ 修复: 必须先赋值，才能在后续逻辑中使用 self.strategy
        self.strategy = strategy
        self.forest_density = forest_density
        self.current_id = 0
        self.game_over = False
        
        # 1. 地图生成
        border_x = width // 2
        gap_size = 5 # 阿登缺口高度
        
        for x in range(width):
            for y in range(height):
                t_type = 'Plain'
                if (border_x - 1 <= x <= border_x + 1) and y < gap_size:
                    t_type = 'Forest'
                elif x == width-1: t_type = 'HQ'
                terrain = TerrainAgent((x, y), self, t_type)
                self.grid.place_agent(terrain, (x, y))

        # 2. 蓝方部署
        fort_budget = int(total_units * moat_investment)
        mobile_budget = total_units - fort_budget
        for y in range(height):
            if y >= gap_size and fort_budget > 0:
                fort = FortAgent((border_x, y), self)
                self.grid.place_agent(fort, (border_x, y))
                fort_budget -= 1
        
        for _ in range(mobile_budget):
            # 🔵 传递 reaction_speed
            blue_tank = MobileUnit(self.next_id(), self, 'Blue', reaction_speed=reaction_speed)
            rand_y = self.random.randint(0, height-1)
            rand_x = self.random.randint(border_x + 1, width - 2)
            self.grid.place_agent(blue_tank, (rand_x, rand_y))
            self.schedule.add(blue_tank)

        # 3. 红方部署
        attacker_count = 10
        for _ in range(attacker_count):
            red_tank = MobileUnit(self.next_id(), self, 'Red')
            
            if self.strategy.startswith("Frontal"):
                rand_y = self.random.randint(gap_size, height - 1)
                start_x = 0
            else:
                rand_y = self.random.randint(0, height - 1)
                start_x = 0

            self.grid.place_agent(red_tank, (start_x, rand_y)) 
            self.schedule.add(red_tank)

        # 数据收集
        self.datacollector = DataCollector(
            model_reporters={
                "Red_Infiltrators": lambda m: sum([
                    1 for a in m.schedule.agents 
                    if isinstance(a, MobileUnit) and a.team == 'Red' and a.pos is not None and a.pos[0] > border_x
                ])
            }
        )

    def next_id(self):
        self.current_id += 1
        return self.current_id

    def step(self):
        if not self.game_over:
            self.datacollector.collect(self)
            self.schedule.step()

# ==========================================
# 3. 辅助函数 (保持不变)
# ==========================================

def plot_battlefield(model):
    width, height = model.grid.width, model.grid.height
    terrain_map = np.zeros((width, height))
    unit_map = np.zeros((width, height))
    
    for content, (x, y) in model.grid.coord_iter():
        for agent in content:
            if isinstance(agent, TerrainAgent):
                if agent.terrain_type == 'Forest': terrain_map[x][y] = 1
            elif isinstance(agent, FortAgent): unit_map[x][y] = 1
            elif isinstance(agent, MobileUnit):
                if agent.team == 'Blue': unit_map[x][y] = 2
                if agent.team == 'Red': unit_map[x][y] = 3

    fig, ax = plt.subplots(figsize=(6, 6))
    cmap_terrain = mcolors.ListedColormap(['#f0f0f0', '#90ee90']) 
    ax.imshow(terrain_map.T, cmap=cmap_terrain, interpolation='nearest', origin='lower', alpha=0.3)
    
    fort_x, fort_y = np.where(unit_map == 1)
    ax.scatter(fort_x, fort_y, c='black', marker='s', s=180, label='Maginot Line')
    
    blue_x, blue_y = np.where(unit_map == 2)
    ax.scatter(blue_x, blue_y, c='blue', marker='o', s=100, label='Mobile Reserve')
    
    red_x, red_y = np.where(unit_map == 3)
    ax.scatter(red_x, red_y, c='red', marker='>', s=100, label='German Panzers')
    
    border_x = width // 2
    ax.add_patch(plt.Rectangle((border_x - 0.5, -0.5), 1, 5, color='green', alpha=0.2))
    ax.text(border_x, 2, "The Gap", color='green', ha='center', fontweight='bold')
    
    ax.set_xticks([]); ax.set_yticks([])
    ax.legend(loc='upper left', fontsize='small')
    ax.set_title(f"Simulation Step: {model.schedule.steps}")
    return fig

def render_real_map():
    # ... (保持原有的 PyDeck 地图逻辑不变)
    maginot_data = [
        {"name": "Fort Hackenberg", "lat": 49.35, "lon": 6.36, "elev": 20000},
        {"name": "Fort Hochwald", "lat": 48.95, "lon": 7.85, "elev": 20000},
        {"name": "Strasbourg Sector", "lat": 48.57, "lon": 7.75, "elev": 15000},
        {"name": "Colmar Sector", "lat": 48.07, "lon": 7.36, "elev": 15000},
    ]
    df_forts = pd.DataFrame(maginot_data)
    ardennes_data = [{"lat": 49.8 + np.random.normal(0, 0.15), "lon": 5.5 + np.random.normal(0, 0.15)} for _ in range(40)]
    df_ardennes = pd.DataFrame(ardennes_data)
    blitz_path = [{"path": [[6.5, 50.8], [6.0, 50.2], [5.5, 49.8], [4.9, 49.7], [2.5, 49.0]], "color": [255, 0, 0, 200]}]

    layer_forts = pdk.Layer("ColumnLayer", data=df_forts, get_position=["lon", "lat"], get_elevation="elev", elevation_scale=1, radius=6000, get_fill_color=[0, 0, 255, 180], pickable=True)
    layer_ardennes = pdk.Layer("HexagonLayer", data=df_ardennes, get_position=["lon", "lat"], radius=8000, elevation_scale=30, get_fill_color=[34, 139, 34, 150], extruded=True)
    layer_attack = pdk.Layer("PathLayer", data=blitz_path, get_path="path", get_color="color", width_scale=20, width_min_pixels=3, get_width=3000)

    view_state = pdk.ViewState(latitude=49.0, longitude=5.5, zoom=6, pitch=50, bearing=10)

    deck = pdk.Deck(
        # 🟢 修复点：改用内置的 CARTO_ROAD 样式（无需 Token，稳定显示）
        map_style=pdk.map_styles.CARTO_ROAD, 
        
        initial_view_state=view_state,
        layers=[layer_ardennes, layer_forts, layer_attack],
        tooltip={"text": "{name}"}
    )
    return deck


# ==========================================
# 4. Streamlit 主程序 UI
# ==========================================

st.set_page_config(layout="wide", page_title="P004: 马奇诺防线陷阱")

try:
    st.sidebar.image("https://assets.zyrosite.com/cdn-cgi/image/format=auto,w=768,fit=crop,q=95/1evUiS818YahKfZE/pythonlogo2-AfiMET3ydIQjjfId.png", width=100)
except:
    st.sidebar.markdown("**[Python Strategic Lab]**")

st.sidebar.markdown("### [🔗 Python历史战略实验室](https://www.pystrategylab.com)")
st.sidebar.markdown("---")
st.sidebar.markdown("### 🏰 P004: 护城河陷阱 (The Moat Trap)")

# 🧱 现有参数
moat_investment = st.sidebar.slider("🧱 护城河投入 (修墙预算)", 0.0, 1.0, 0.9, 0.1)
# 在 sidebar 部分增加一个滑块
blue_total_units = st.sidebar.slider("🔵 蓝方总兵力 (Total Budget)", 10, 100, 40)

# 🌲 新增参数 1：阿登森林密度
forest_density = st.sidebar.slider("🌲 阿登森林密度 (阻力)", 0.0, 0.9, 0.3, 0.1, help="密度越高，红方部队在缺口处'陷入泥潭'的概率越大")

# ⚡ 新增参数 2：预备队反应速度
reaction_speed = st.sidebar.slider("⚡ 预备队反应速度", 0.1, 1.0, 0.5, 0.1, help="速度越低，蓝方部队越可能在本回合'发呆' (模拟官僚主义/通讯混乱)")

collapse_threshold = st.sidebar.slider("📉 风险承受阈值 (允许突破数)", 1, 10, 3, help="只有当超过这么多红方单位突破防线时，系统才判定失败。")

strategy_mode = st.sidebar.radio("⚔️ 红方进攻模式", ["Frontal (一战逻辑)", "Blitzkrieg (闪电战)"], index=1)
run_btn = st.sidebar.button("🚀 开始战争推演")

st.title("🏰 P004: 马奇诺防线与护城河陷阱")

try:
    st.image("https://assets.zyrosite.com/1evUiS818YahKfZE/e-c-ay-e-oe2co-9jPakfGYucSonJmo.jpg", width=600, caption="历史上的马奇诺防线：坚固的防线在阿登森林戛然而止。")
except:
    st.write("(Image failed to load)")

st.markdown("""
> **"我们准备好了上一场战争，却输掉了下一场战争。"**

本模拟器展示了**“静态护城河”**的失效。
* **马奇诺防线 (蓝色)**：企业过去的壁垒（专利、渠道）。
* **阿登森林 (绿色缺口)**：被忽略的新技术路径。
* **新增变量**：你可以调整 **森林阻力**（技术门槛）和 **反应速度**（组织敏捷度），观察结果如何变化。
""")

if run_btn:
    # 传递新参数到模型
    model = MaginotModel(
        width=20, height=20, 
        moat_investment=moat_investment, 
        strategy=strategy_mode,
        forest_density=forest_density,  # 传入
        reaction_speed=reaction_speed,
        total_units=blue_total_units,
        collapse_threshold=collapse_threshold # 传入

    )
    
    col1, col2 = st.columns([1, 1])
    with col1:
        st.subheader("🗺️ 抽象博弈推演")
        map_placeholder = st.empty()
    with col2:
        st.subheader("📊 渗透率分析")
        chart_placeholder = st.empty()
        status_placeholder = st.empty()

    for i in range(30):
        if model.game_over:
            status_placeholder.error("🚨 巴黎沦陷！红方绕过防线获胜！")
            break  
        model.step()
        
        fig = plot_battlefield(model)
        map_placeholder.pyplot(fig)
        plt.close(fig)
        
        data = model.datacollector.get_model_vars_dataframe()
        chart_placeholder.line_chart(data)
        time.sleep(0.05)
    
    if not model.game_over:
        # 根据情况给出不同的评价
        if moat_investment > 0.8 and strategy_mode.startswith("Frontal"):
            status_placeholder.success("🛡️ 防守成功！静态防线完美挡住了正面进攻。")
        elif forest_density > 0.7:
             status_placeholder.warning("⚠️ 进攻停滞：阿登森林太密了，德军坦克卡在树林里了。")
        elif reaction_speed > 0.8:
             status_placeholder.success("🛡️ 动态防御：预备队反应神速，填补了缺口！")
        else:
            status_placeholder.warning("⚠️ 僵持阶段...")

    st.divider()

    tab1, tab2, tab3 = st.tabs(["💼 MBA 商业洞察复盘", "🏛️ 历史原型", "🗺️ 真实地形 (GIS)"])
    
    with tab1:
        if strategy_mode.startswith("Frontal"):
            st.markdown(f"""
            ### 🛡️ PHSL 智库深度复盘：同质化竞争的陷阱

            **1. 对称博弈的绞肉机 (The Meat Grinder of Symmetrical Warfare)**
            * **现象**：红方试图直接冲击您拥有 {moat_investment*100}% 预算加持的堡垒，结果全部阵亡。
            * **洞察**：**同质化竞争 = 自杀**。在商业中，试图在行业巨头最擅长的领域（如百度的搜索、腾讯的社交、阿里的电商）进行正面挑战，通常只会沦为炮灰。
            * **教训**：作为进攻方，如果你的产品没有“结构性差异”（如阿登森林那样的路径），仅仅靠“更好一点”或“更便宜一点”（正面硬刚），是无法击穿护城河的。

            

            **2. 静态壁垒的红利期 (The Dividend of Static Moats)**
            * **现象**：在这种模式下，您的“马奇诺防线”完美生效。
            * **洞察**：**在技术停滞期，资源即真理**。当市场上没有颠覆性技术（No Blitzkrieg）时，拥有牌照、专利、资金壁垒的企业可以躺着赚钱。
            * **现实映射**：这就是为什么可口可乐和百事可乐能在此消彼长的价格战中垄断百年。因为没有第三方能绕过他们的品牌和渠道壁垒。

            **3. 进攻方的“平庸之恶” (The Banality of "Me-Too")**
            * **现象**：红方只是机械地执行寻路算法，撞死在墙上。
            * **洞察**：**懒惰的战略比懒惰的执行更可怕**。很多失败的创业项目，本质上只是把巨头做过的事情重新做了一遍（Me-Too Products），却妄图得到不同的结果。
            """)
        
        # 🔴 分支二：如果红方选择“闪电战” (二战逻辑)
        else:
            st.markdown(f"""

        ### PHSL 智库深度复盘：从防御到生存 —— 动态能力的胜利

        **1. 资源错配 (Resource Mismatch)**

        您投入了 **{moat_investment*100}%** 的预算修墙。这些墙变成了沉没成本。红方根本没有去碰您的墙，而是钻了空子。


        **2. 商业隐喻：诺基亚 vs 苹果**

        * **诺基亚的马奇诺**：超强抗摔、全球渠道。

        * **苹果的阿登森林**：触摸屏交互。乔布斯没有去攻打诺基亚的“抗摔性”，而是绕过去重新定义了战场。
        
        **3. 完美的代价是无穷大 (The Cost of Perfection)**
        * **现象**：即便您将蓝方兵力拉到 95+，可能依然会有 1 个红方单位通过“运气”或“拥堵”溜过去。
        * **洞察**：**边际效用递减**。拦截前 90% 的敌人只需要 40% 的资源，但为了拦截最后那 1% 的敌人，您需要投入指数级的资源。
        * **决策**：不要试图追求“零风险”。为了封杀某一个小竞品而发动无限制的价格战，往往会导致自身的 ROI（投资回报率）崩盘。

        

        **4. 灰度生存法则 (Survival in the Gray Zone)**
        * **现象**：允许红方突破数量 < {model.collapse_threshold} 时，系统依然判定胜利。
        * **洞察**：**反脆弱性 (Antifragility)**。真正的强者不是“不让敌人进来”，而是“敌人进来了也弄不死我”。
        * **现实映射**：**微软 (Microsoft) 的移动端败局**。当年 iOS 和 Android 彻底击穿了 Windows Mobile 的防线（红方突破），微软失去了移动互联网入口。但纳德拉选择了**接受现实**（灰度生存），不再死磕移动系统，而是将资源集结于 **Azure 云计算与 AI**（蓝方新主力）。虽然防线被破，但微软并未崩溃，反而依靠新生态位重回世界第一。

        **5. 动态能力的胜利 (Dynamic Capabilities)**
        * **现象**：蓝方不再发呆，而是全图感知并自动向缺口集结。
        * **洞察**：**资源流动性 > 资源总量**。
        * **教训**：很多大公司死掉不是因为没有资源（蓝方兵力），而是因为资源被锁死在旧的部门里（地形阻隔/被草地卡住）。打破部门墙，让资源涌向炮火声最响的地方，才是生存之道。

        """)
    


    with tab2:
        st.markdown("### 历史的教训")
        st.markdown("1940年法军其实有精锐的装甲师，但**通讯落后（没有无线电）**导致指挥链极慢（反应速度低）。而德军坦克虽然也被森林阻挡（森林密度），但古德里安强行急行军突破了地理限制。")

    with tab3:
        st.markdown("### 🌍 真实地形指挥部 (Powered by PyDeck)")
        st.info("右键按住可旋转地图。观察蓝色的**静态防线**是如何被红色的**动态路径**绕过的。")
        deck_chart = render_real_map()
        st.pydeck_chart(deck_chart)

else:
    st.info("👈 请在左侧调整投资比例、进攻模式、地形密度和反应速度。")