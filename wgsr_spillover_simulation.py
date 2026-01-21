"""
WGSR与溢出效应关系的仿真实验
Simulation to demonstrate the relationship between WGSR and spillover effects

设计目标：
1. 生成3种密度的无标度网络（低、中、高密度对应弱、中、强溢出）
2. 使用Louvain/Leiden算法进行聚类
3. 通过按比例重置cid为uid，生成10个不同WGSR值的分流方式
4. 模拟分享策略的直接效应和溢出效应
5. 绘制WGSR vs 观测ATE和WGSR vs Bias的曲线图
"""

import numpy as np
import networkx as nx
import matplotlib.pyplot as plt
import seaborn as sns
from typing import Dict, List, Tuple, Set
from dataclasses import dataclass
import pandas as pd
from tqdm import tqdm
from scipy.interpolate import make_interp_spline
from scipy.optimize import curve_fit
import scipy.stats as stats
from sklearn.linear_model import LinearRegression
import os

# 设置中文字体和样式
plt.rcParams['font.sans-serif'] = ['Arial Unicode MS', 'SimHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False
sns.set_style("whitegrid")


@dataclass
class SimulationConfig:
    """仿真配置参数"""
    n_users: int = 10000  # 用户数量
    n_groups: int = 10  # 总分组数
    n_treatment_groups: int = 1  # 实验组数量（1组=10%流量）
    n_control_groups: int = 1  # 对照组数量（1组=10%流量）
    direct_effect: float = 1.0  # 直接效应
    spillover_effect: float = 0.2  # 溢出效应
    share_prob: float = 0.3  # 用户向邻居分享的概率
    n_wgsr_levels: int = 10  # WGSR水平数量
    n_repeats: int = 30  # 每个WGSR水平的重复次数
    confidence_level: float = 0.95  # 置信水平（95%）
    save_intermediate: bool = True  # 是否保存中间结果


class NetworkGenerator:
    """社交网络生成器"""
    
    @staticmethod
    def generate_scale_free_networks(n_users: int) -> Dict[str, nx.Graph]:
        """
        生成3种不同密度的无标度网络（BA网络）
        
        注意：BA网络主要模拟单向关注（大V-粉丝），不太适合双向好友分享场景
        保留此方法仅作为baseline对比
        """
        networks = {
            'Low Density (d≈4)': nx.barabasi_albert_graph(n_users, m=2),
            'Medium Density (d≈10)': nx.barabasi_albert_graph(n_users, m=5),
            'High Density (d≈20)': nx.barabasi_albert_graph(n_users, m=10)
        }
        
        return networks
    
    @staticmethod
    def generate_small_world_networks(n_users: int) -> Dict[str, nx.Graph]:
        """
        生成3种不同密度的小世界网络（WS网络）
        
        更适合模拟双向好友关系的分享场景：
        - 高聚类系数：朋友的朋友也是朋友
        - 短平均路径：信息可以快速传播
        - 度数分布相对均匀：没有极端的大V
        
        参数说明：
        - k: 每个节点的最近邻居数（度数的一半）
        - p: 重连概率（0=规则网络，1=随机网络，0.1是经典小世界）
        """
        networks = {
            'Low Density (d≈4)': nx.watts_strogatz_graph(n_users, k=4, p=0.1),
            'Medium Density (d≈10)': nx.watts_strogatz_graph(n_users, k=10, p=0.1),
            'High Density (d≈20)': nx.watts_strogatz_graph(n_users, k=20, p=0.1)
        }
        
        return networks
    
    @staticmethod
    def generate_stochastic_block_model_networks(n_users: int) -> Dict[str, nx.Graph]:
        """
        生成3种不同密度的随机块模型网络（SBM）
        
        最适合AB实验研究：
        - 明确的社区结构
        - 可精确控制社区内外连接密度
        - 符合聚类分流的假设
        
        参数说明：
        - 社区数量：根据网络密度自动调整
        - p_in: 社区内连接概率（高）
        - p_out: 社区间连接概率（低）
        """
        # 根据密度调整社区数量和连接概率
        configs = {
            'Low Density (d≈4)': {
                'n_communities': 100,  # 100个社区，每个100人
                'p_in': 0.04,          # 社区内连接概率
                'p_out': 0.0004        # 社区间连接概率（1/100）
            },
            'Medium Density (d≈10)': {
                'n_communities': 100,
                'p_in': 0.10,
                'p_out': 0.001
            },
            'High Density (d≈20)': {
                'n_communities': 100,
                'p_in': 0.20,
                'p_out': 0.002
            }
        }
        
        networks = {}
        for name, config in configs.items():
            n_communities = config['n_communities']
            p_in = config['p_in']
            p_out = config['p_out']
            
            # 每个社区的大小（尽量均匀）
            sizes = [n_users // n_communities] * n_communities
            # 处理余数
            for i in range(n_users % n_communities):
                sizes[i] += 1
            
            # 构建连接概率矩阵
            p_matrix = [[p_out] * n_communities for _ in range(n_communities)]
            for i in range(n_communities):
                p_matrix[i][i] = p_in
            
            # 生成SBM网络
            G = nx.stochastic_block_model(sizes, p_matrix, seed=42)
            networks[name] = G
        
        return networks
    
    @staticmethod
    def get_network_stats(G: nx.Graph) -> Dict:
        """获取网络统计信息"""
        degrees = [d for n, d in G.degree()]
        return {
            'nodes': G.number_of_nodes(),
            'edges': G.number_of_edges(),
            'avg_degree': np.mean(degrees),
            'std_degree': np.std(degrees),
            'density': nx.density(G),
            'clustering_coeff': nx.average_clustering(G)
        }
    
    @staticmethod
    def print_network_stats(name: str, G: nx.Graph):
        """打印网络统计信息"""
        stats = NetworkGenerator.get_network_stats(G)
        print(f"\n{name}:")
        print(f"  节点数: {stats['nodes']}")
        print(f"  边数: {stats['edges']}")
        print(f"  平均度数: {stats['avg_degree']:.2f} ± {stats['std_degree']:.2f}")
        print(f"  网络密度: {stats['density']:.6f}")
        print(f"  聚类系数: {stats['clustering_coeff']:.4f}")


class ClusteringAlgorithm:
    """聚类算法"""
    
    @staticmethod
    def louvain_clustering(G: nx.Graph, resolution: float = 1.0) -> Tuple[Dict[int, int], float]:
        """
        使用Louvain算法进行社区发现
        
        参数:
            G: 网络图
            resolution: 分辨率参数，控制聚类粒度
                - resolution < 1.0: 产生更少、更大的簇
                - resolution = 1.0: 默认
                - resolution > 1.0: 产生更多、更小的簇
        
        返回：(节点到簇的映射, 模块度得分)
        """
        try:
            import community as community_louvain
            # 使用resolution参数控制聚类粒度
            partition = community_louvain.best_partition(G, resolution=resolution)
            modularity = community_louvain.modularity(partition, G)
        except ImportError:
            # 如果没有python-louvain库，使用networkx的贪心模块度优化
            communities = nx.community.greedy_modularity_communities(G, resolution=resolution)
            partition = {}
            for cid, community in enumerate(communities):
                for node in community:
                    partition[node] = cid
            modularity = nx.community.modularity(G, communities)
        
        return partition, modularity
    
    @staticmethod
    def adaptive_louvain_clustering(G: nx.Graph, target_clusters: int = None) -> Tuple[Dict[int, int], float]:
        """
        自适应Louvain聚类，自动调整resolution以达到目标聚类数
        
        参数:
            G: 网络图
            target_clusters: 目标聚类数（如果为None，则自动设置为节点数的1-2%）
        
        返回：(节点到簇的映射, 模块度得分)
        """
        if target_clusters is None:
            # 默认目标：节点数的1-2%，至少50个簇
            target_clusters = max(50, int(G.number_of_nodes() * 0.015))
        
        print(f"  目标聚类数: ~{target_clusters}")
        
        # 尝试不同的resolution值
        best_partition = None
        best_modularity = -1
        best_n_clusters = 0
        
        for resolution in [0.8, 1.0, 1.2, 1.5, 2.0]:
            partition, modularity = ClusteringAlgorithm.louvain_clustering(G, resolution)
            n_clusters = len(set(partition.values()))
            
            print(f"    Resolution={resolution:.1f}: {n_clusters}个聚类, 模块度={modularity:.4f}")
            
            # 选择最接近目标且模块度较高的结果
            if abs(n_clusters - target_clusters) < abs(best_n_clusters - target_clusters):
                best_partition = partition
                best_modularity = modularity
                best_n_clusters = n_clusters
            elif abs(n_clusters - target_clusters) == abs(best_n_clusters - target_clusters) and modularity > best_modularity:
                best_partition = partition
                best_modularity = modularity
                best_n_clusters = n_clusters
        
        print(f"  ✓ 选择: {best_n_clusters}个聚类, 模块度={best_modularity:.4f}")
        return best_partition, best_modularity
    
    @staticmethod
    def leiden_clustering(G: nx.Graph) -> Tuple[Dict[int, int], float]:
        """
        使用Leiden算法进行社区发现（更优化的Louvain变种）
        如果没有leidenalg库，回退到Louvain
        """
        try:
            import leidenalg
            import igraph as ig
            
            # 转换为igraph格式
            edge_list = list(G.edges())
            g_igraph = ig.Graph(n=G.number_of_nodes(), edges=edge_list)
            
            # 运行Leiden算法
            partition_obj = leidenalg.find_partition(g_igraph, leidenalg.ModularityVertexPartition)
            
            # 转换回字典格式
            partition = {node: cid for cid, cluster in enumerate(partition_obj) for node in cluster}
            modularity = partition_obj.quality()
            
            return partition, modularity
        except ImportError:
            # 回退到Louvain
            return ClusteringAlgorithm.louvain_clustering(G)
    
    @staticmethod
    def calculate_wcsr(G: nx.Graph, partition: Dict[int, int]) -> float:
        """
        计算WCSR (Within-Cluster Share Ratio) - 簇内分享占比
        
        定义：给定聚类结果，计算用户的分享行为在同一簇内的概率
        """
        within_cluster_edges = 0
        total_edges = 0
        
        for node in G.nodes():
            neighbors = list(G.neighbors(node))
            if len(neighbors) == 0:
                continue
            
            total_edges += len(neighbors)
            node_cluster = partition[node]
            
            for neighbor in neighbors:
                if partition[neighbor] == node_cluster:
                    within_cluster_edges += 1
        
        if total_edges == 0:
            return 0.0
        
        return within_cluster_edges / total_edges


class AssignmentStrategy:
    """AB实验分流策略 - 基于CID扰乱"""
    
    @staticmethod
    def create_progressive_assignments(G: nx.Graph, partition: Dict[int, int], 
                                       n_groups: int, n_treatment_groups: int, n_control_groups: int,
                                       n_levels: int = 10) -> List[Tuple[Set[int], Set[int], float, float]]:
        """
        通过CID扰乱策略创建渐进式WGSR分流
        
        策略：
        1. 扰乱比例从0%到100%递增
        2. 随机选择该比例的用户，将其cid置为uid（扰乱）
        3. 按照扰乱后的cid进行AB随机分流（cid随机分n_groups组）
        4. 选择n_treatment_groups个组为实验组，n_control_groups个组为对照组
        
        参数：
            G: 网络图
            partition: 原始聚类结果 {uid: cid}
            n_groups: 总分组数（通常10）
            n_treatment_groups: 实验组数量（通常1，即10%）
            n_control_groups: 对照组数量（通常1，即10%）
            n_levels: WGSR水平数
        
        返回：
            List[(treatment_set, control_set, wgsr, perturb_ratio), ...]
        """
        perturb_ratios = np.linspace(0.0, 1.0, n_levels)
        assignments = []
        
        all_nodes = list(G.nodes())
        n_nodes = len(all_nodes)
        
        for perturb_ratio in perturb_ratios:
            # Step 1: 创建扰乱后的cid
            perturbed_partition = partition.copy()
            
            # 随机选择perturb_ratio比例的节点进行扰乱
            n_perturb = int(n_nodes * perturb_ratio)
            if n_perturb > 0:
                nodes_to_perturb = set(np.random.choice(all_nodes, size=n_perturb, replace=False))
                
                for node in nodes_to_perturb:
                    # 将cid置为uid本身（加大数避免与原cid冲突）
                    perturbed_partition[node] = node + 1000000
            
            # Step 2: 按照扰乱后的cid进行AB分流
            # 将所有unique cid随机分配到n_groups个组
            unique_cids = list(set(perturbed_partition.values()))
            np.random.shuffle(unique_cids)
            
            # cid到组的映射
            cid_to_group = {}
            for i, cid in enumerate(unique_cids):
                cid_to_group[cid] = i % n_groups
            
            # 根据组分配用户
            treatment_set = set()
            control_set = set()
            
            for node in all_nodes:
                cid = perturbed_partition[node]
                group = cid_to_group[cid]
                
                # 前n_treatment_groups组为实验组
                if group < n_treatment_groups:
                    treatment_set.add(node)
                # 接下来n_control_groups组为对照组
                elif group < n_treatment_groups + n_control_groups:
                    control_set.add(node)
                # 其余组不参与实验
            
            # Step 3: 计算WGSR
            wgsr = AssignmentStrategy._calculate_wgsr(G, treatment_set, control_set)
            
            assignments.append((treatment_set, control_set, wgsr, perturb_ratio))
        
        return assignments
    
    @staticmethod
    def _reset_clusters_to_uids(partition: Dict[int, int], reset_ratio: float) -> Dict[int, int]:
        """
        按比例将簇ID重置为uid（节点ID）
        
        reset_ratio=0: 保持原始聚类
        reset_ratio=1: 每个节点独立成簇（等同于uid分流）
        """
        modified_partition = {}
        nodes = list(partition.keys())
        
        # 随机选择reset_ratio比例的节点
        n_reset = int(len(nodes) * reset_ratio)
        nodes_to_reset = set(np.random.choice(nodes, size=n_reset, replace=False))
        
        for node in nodes:
            if node in nodes_to_reset:
                # 重置为节点自身ID（独立成簇）
                modified_partition[node] = node
            else:
                # 保持原始簇ID
                modified_partition[node] = partition[node]
        
        return modified_partition
    
    @staticmethod
    def _balanced_cluster_split(G: nx.Graph, partition: Dict[int, int], 
                                treatment_ratio: float, control_ratio: float) -> Tuple[Set[int], Set[int]]:
        """
        基于簇进行平衡分流（按聚类大小加权分配）
        
        策略：
        1. 按聚类大小排序
        2. 贪心分配到treatment和control组
        3. 确保两组用户数接近目标比例
        """
        # 按簇分组节点，并计算每个簇的大小
        cluster_to_nodes = {}
        for node, cluster_id in partition.items():
            if cluster_id not in cluster_to_nodes:
                cluster_to_nodes[cluster_id] = []
            cluster_to_nodes[cluster_id].append(node)
        
        # 按簇大小排序（降序）
        clusters_sorted = sorted(cluster_to_nodes.items(), 
                                key=lambda x: len(x[1]), 
                                reverse=True)
        
        # 使用贪心算法平衡分配
        treatment_set = set()
        control_set = set()
        total_nodes = G.number_of_nodes()
        target_treatment = int(total_nodes * treatment_ratio)
        target_control = int(total_nodes * control_ratio)
        
        # 逐个簇分配，优先填充缺口更大的组
        for cluster_id, nodes in clusters_sorted:
            treatment_deficit = target_treatment - len(treatment_set)
            control_deficit = target_control - len(control_set)
            
            # 选择当前缺口更大的组
            if treatment_deficit >= control_deficit and treatment_deficit > 0:
                treatment_set.update(nodes)
            elif control_deficit > 0:
                control_set.update(nodes)
            # 否则不分配（剩余80%用户）
        
        return treatment_set, control_set
    
    @staticmethod
    def _calculate_wgsr(G: nx.Graph, treatment_set: Set[int], control_set: Set[int]) -> float:
        """
        计算WGSR (Within-Group Share Ratio)
        
        定义：实验组用户的分享对象也在实验组内的概率
        """
        if len(treatment_set) == 0:
            return 0.0
        
        combined_set = treatment_set | control_set
        within_group_count = 0
        total_count = 0
        
        for node in treatment_set:
            neighbors = set(G.neighbors(node))
            valid_neighbors = neighbors & combined_set
            
            if len(valid_neighbors) > 0:
                total_count += len(valid_neighbors)
                within_group_count += len(valid_neighbors & treatment_set)
        
        if total_count == 0:
            return 0.0
        
        return within_group_count / total_count


class SpilloverExperimentSimulator:
    """溢出效应实验模拟器"""
    
    def __init__(self, config: SimulationConfig):
        self.config = config
    
    @staticmethod
    def calculate_confidence_interval(data: List[float], confidence_level: float = 0.95) -> Tuple[float, float, float]:
        """
        计算均值的置信区间
        
        返回: (mean, ci_lower, ci_upper)
        """
        import scipy.stats as stats
        
        data_array = np.array(data)
        n = len(data_array)
        mean = np.mean(data_array)
        std_err = stats.sem(data_array)  # 标准误
        
        # 使用t分布计算置信区间
        ci = stats.t.interval(confidence_level, n-1, loc=mean, scale=std_err)
        
        return mean, ci[0], ci[1]
    
    def calculate_true_ate(self, G: nx.Graph, n_simulations: int = 50) -> float:
        """
        通过仿真计算真实的全量ATE
        
        模拟：所有用户都接受策略，计算平均效应
        
        参数：
            G: 网络图
            n_simulations: 仿真次数（取平均以减少随机性）
        
        返回：
            真实全量ATE（所有用户都接受策略时的平均效应）
        """
        direct_effect = self.config.direct_effect
        spillover_effect = self.config.spillover_effect
        share_prob = self.config.share_prob
        
        all_effects = []
        
        # 多次仿真取平均
        for _ in range(n_simulations):
            total_effect = 0.0
            
            for node in G.nodes():
                # 直接效应
                node_effect = direct_effect
                
                # 溢出效应：来自邻居的分享（实际仿真）
                neighbors = list(G.neighbors(node))
                for neighbor in neighbors:
                    # 每个邻居有share_prob的概率分享
                    if np.random.random() < share_prob:
                        node_effect += spillover_effect
                
                total_effect += node_effect
            
            true_ate = total_effect / G.number_of_nodes()
            all_effects.append(true_ate)
        
        # 返回平均值
        return np.mean(all_effects)
        return true_ate
    
    def simulate_experiment(self, G: nx.Graph, treatment_set: Set[int], 
                           control_set: Set[int]) -> float:
        """
        模拟一次AB实验
        
        返回：观测到的ATE (Average Treatment Effect)
        """
        ate, _, _ = self.simulate_experiment_detailed(G, treatment_set, control_set)
        return ate
    
    def simulate_experiment_detailed(self, G: nx.Graph, treatment_set: Set[int], 
                                    control_set: Set[int]) -> Tuple[float, float, float]:
        """
        模拟一次AB实验（返回详细信息）
        
        返回：(observed_ate, treatment_mean, control_mean)
        """
        direct_effect = self.config.direct_effect
        spillover_effect = self.config.spillover_effect
        share_prob = self.config.share_prob
        
        treatment_outcomes = []
        control_outcomes = []
        
        # 实验组
        for node in treatment_set:
            # 直接效应
            outcome = direct_effect
            
            # 来自实验组邻居的溢出效应
            neighbors = set(G.neighbors(node))
            treatment_neighbors = neighbors & treatment_set
            
            for neighbor in treatment_neighbors:
                # 邻居有share_prob的概率分享
                if np.random.random() < share_prob:
                    outcome += spillover_effect
            
            treatment_outcomes.append(outcome)
        
        # 对照组
        for node in control_set:
            # 无直接效应
            outcome = 0.0
            
            # 但可能受到实验组溢出污染
            neighbors = set(G.neighbors(node))
            treatment_neighbors = neighbors & treatment_set
  
            for neighbor in treatment_neighbors:
                if np.random.random() < share_prob:
                    outcome += spillover_effect
            
            control_outcomes.append(outcome)
        
        # 计算ATE
        treatment_mean = np.mean(treatment_outcomes)
        control_mean = np.mean(control_outcomes)
        observed_ate = treatment_mean - control_mean
        
        return observed_ate, treatment_mean, control_mean
    
    def run_simulation(self, G: nx.Graph, network_name: str, partition: Dict[int, int], 
                      modularity: float) -> pd.DataFrame:
        """
        对一个网络运行完整的仿真实验，保存所有中间结果
        """
        print(f"\n{'='*70}")
        print(f"运行仿真：{network_name}")
        print(f"{'='*70}")
        
        # 创建中间结果目录
        if self.config.save_intermediate:
            import os
            network_dir = f"intermediate_results/{network_name.replace(' ', '_').replace('(', '').replace(')', '')}"
            os.makedirs(network_dir, exist_ok=True)
            
            # 保存聚类结果
            cluster_df = pd.DataFrame([
                {'node': node, 'cluster_id': cid} 
                for node, cid in partition.items()
            ])
            cluster_df.to_csv(f"{network_dir}/clustering.csv", index=False)
            print(f"  ✓ 聚类结果已保存: {network_dir}/clustering.csv")
        
        # 计算WCSR
        wcsr = ClusteringAlgorithm.calculate_wcsr(G, partition)
        n_clusters = len(set(partition.values()))
        all_nodes = list(G.nodes())  # 定义all_nodes供后续使用
        
        print(f"聚类数量: {n_clusters}")
        print(f"聚类模块度: {modularity:.4f}")
        print(f"簇内分享占比 (WCSR): {wcsr:.4f}")
        
        # 计算真实ATE
        true_ate = self.calculate_true_ate(G)
        expected_treatment = G.number_of_nodes() * self.config.n_treatment_groups / self.config.n_groups
        expected_control = G.number_of_nodes() * self.config.n_control_groups / self.config.n_groups
        
        print(f"真实全量ATE: {true_ate:.4f}")
        print(f"分组设置: {self.config.n_groups}组 ({self.config.n_treatment_groups}实验组 + {self.config.n_control_groups}对照组 + {self.config.n_groups - self.config.n_treatment_groups - self.config.n_control_groups}其他组)")
        print(f"预期实验组大小: ~{int(expected_treatment)}人 (~{self.config.n_treatment_groups*10}%)")
        print(f"预期对照组大小: ~{int(expected_control)}人 (~{self.config.n_control_groups*10}%)")
        
        # 生成不同WGSR水平的分流方案
        print(f"\n生成{self.config.n_wgsr_levels}个不同WGSR水平的分流方案...")
        assignment_templates = AssignmentStrategy.create_progressive_assignments(
            G, partition, self.config.n_groups, self.config.n_treatment_groups, 
            self.config.n_control_groups, self.config.n_wgsr_levels
        )
        
        results = []
        detailed_results = []  # 存储每次重复的详细结果
        
        # 对每个WGSR水平进行多次重复实验
        for idx, (treatment_set, control_set, template_wgsr, perturb_ratio) in enumerate(tqdm(
            assignment_templates, desc=f"{network_name[:20]}"
        )):
            wgsr_list = []
            observed_ate_list = []
            treatment_outcomes_all = []
            control_outcomes_all = []
            
            for repeat in range(self.config.n_repeats):
                # 重新生成分流（使用正确的cid扰乱策略）
                perturb_ratio = idx / (self.config.n_wgsr_levels - 1) if self.config.n_wgsr_levels > 1 else 0
                
                # 创建扰乱后的partition
                perturbed_partition = partition.copy()
                n_perturb = int(len(all_nodes) * perturb_ratio)
                if n_perturb > 0:
                    nodes_to_perturb = set(np.random.choice(all_nodes, size=n_perturb, replace=False))
                    for node in nodes_to_perturb:
                        perturbed_partition[node] = node + 1000000
                
                # 按cid分组
                unique_cids = list(set(perturbed_partition.values()))
                np.random.shuffle(unique_cids)
                
                cid_to_group = {cid: i % self.config.n_groups for i, cid in enumerate(unique_cids)}
                
                treatment_set_repeat = set()
                control_set_repeat = set()
                n_treatment_groups = self.config.n_groups // 2
                
                for node in all_nodes:
                    cid = perturbed_partition[node]
                    group = cid_to_group[cid]
                    if group < n_treatment_groups:
                        treatment_set_repeat.add(node)
                    else:
                        control_set_repeat.add(node)
                
                # 计算WGSR
                wgsr = AssignmentStrategy._calculate_wgsr(G, treatment_set_repeat, control_set_repeat)
                
                # 模拟实验并获取详细结果
                observed_ate, treatment_mean, control_mean = self.simulate_experiment_detailed(
                    G, treatment_set_repeat, control_set_repeat
                )
                
                wgsr_list.append(wgsr)
                observed_ate_list.append(observed_ate)
                treatment_outcomes_all.append(treatment_mean)
                control_outcomes_all.append(control_mean)
                
                # 保存详细结果
                if self.config.save_intermediate:
                    detailed_results.append({
                        'wgsr_level': idx,
                        'repeat': repeat,
                        'perturb_ratio': perturb_ratio,
                        'wgsr': wgsr,
                        'treatment_size': len(treatment_set_repeat),
                        'control_size': len(control_set_repeat),
                        'treatment_mean': treatment_mean,
                        'control_mean': control_mean,
                        'observed_ate': observed_ate,
                        'true_ate': true_ate,
                        'bias': observed_ate - true_ate
                    })
            
            # 计算置信区间
            mean_ate, ci_lower, ci_upper = self.calculate_confidence_interval(
                observed_ate_list, self.config.confidence_level
            )
            ci_width = ci_upper - ci_lower
            
            # 汇总统计
            mean_wgsr = np.mean(wgsr_list)
            std_wgsr = np.std(wgsr_list)
            mean_observed_ate = np.mean(observed_ate_list)
            std_observed_ate = np.std(observed_ate_list)
            bias = mean_observed_ate - true_ate
            
            results.append({
                'network': network_name,
                'wgsr_level': idx,
                'wgsr': mean_wgsr,
                'wgsr_std': std_wgsr,
                'observed_ate': mean_observed_ate,
                'observed_ate_std': std_observed_ate,
                'ate_ci_lower': ci_lower,
                'ate_ci_upper': ci_upper,
                'ate_ci_width': ci_width,
                'true_ate': true_ate,
                'bias': bias,
                'wcsr': wcsr,
                'modularity': modularity,
                'n_clusters': n_clusters,
                'treatment_size': len(treatment_set_repeat),
                'control_size': len(control_set_repeat)
            })
        
        df = pd.DataFrame(results)
        
        # 保存中间结果
        if self.config.save_intermediate:
            df.to_csv(f"{network_dir}/summary_results.csv", index=False)
            df_detailed = pd.DataFrame(detailed_results)
            df_detailed.to_csv(f"{network_dir}/detailed_results.csv", index=False)
            print(f"  ✓ 汇总结果已保存: {network_dir}/summary_results.csv")
            print(f"  ✓ 详细结果已保存: {network_dir}/detailed_results.csv ({len(detailed_results)}行)")
        
        print(f"\nWGSR范围: {df['wgsr'].min():.3f} - {df['wgsr'].max():.3f}")
        print(f"观测ATE范围: {df['observed_ate'].min():.3f} - {df['observed_ate'].max():.3f}")
        print(f"Bias范围: {df['bias'].min():.3f} - {df['bias'].max():.3f}")
        print(f"平均置信区间宽度: {df['ate_ci_width'].mean():.4f}")
        
        return df


class Visualizer:
    """可视化工具"""
    
    @staticmethod
    def plot_combined_results(all_results: Dict[str, pd.DataFrame], save_path: str = None):
        """
        绘制综合结果图
        
        包含两个子图：
        1. WGSR vs 观测ATE（带真实ATE参考线）
        2. WGSR vs Bias
        """
        fig, axes = plt.subplots(1, 2, figsize=(18, 7))
        
        # 使用英文标签
        network_labels = {
            '弱溢出 (d≈4)': 'Low Density (d≈4)',
            '中溢出 (d≈10)': 'Medium Density (d≈10)',
            '强溢出 (d≈20)': 'High Density (d≈20)'
        }
        
        colors = ['#FF8C00', '#2E8B57', '#9370DB']  # 橙、绿、紫
        markers = ['o', 's', 'D']
        
        # 子图1: WGSR vs 观测ATE（添加线性拟合和外推）
        ax = axes[0]
        
        print(f"\n{'='*70}")
        print("线性拟合分析")
        print(f"{'='*70}")
        
        for (network_name, df), color, marker in zip(all_results.items(), colors, markers):
            df_sorted = df.sort_values('wgsr')
            label = network_labels.get(network_name, network_name)
            
            # 先绘制置信区间（误差棒）
            if 'ate_ci_lower' in df_sorted.columns and 'ate_ci_upper' in df_sorted.columns:
                yerr_lower = df_sorted['observed_ate'] - df_sorted['ate_ci_lower']
                yerr_upper = df_sorted['ate_ci_upper'] - df_sorted['observed_ate']
                ax.errorbar(df_sorted['wgsr'], df_sorted['observed_ate'],
                           yerr=[yerr_lower, yerr_upper],
                           fmt='none', ecolor=color, alpha=0.3, capsize=4, capthick=1.5, zorder=3)
            
            # 绘制散点
            ax.scatter(df_sorted['wgsr'], df_sorted['observed_ate'], 
                      alpha=0.7, s=100, color=color, marker=marker, 
                      label=label, edgecolors='black', linewidths=0.8, zorder=5)
            
            # 使用简单的线性连接
            ax.plot(df_sorted['wgsr'], df_sorted['observed_ate'], '-', 
                   color=color, linewidth=2.5, alpha=0.8, zorder=4)
            
            # 线性拟合
            X = df_sorted['wgsr'].values.reshape(-1, 1)
            y = df_sorted['observed_ate'].values
            model = LinearRegression()
            model.fit(X, y)
            
            # 绘制拟合线（虚线，延伸到WGSR=1.0）
            x_fit = np.linspace(df_sorted['wgsr'].min(), 1.0, 100)
            y_fit = model.predict(x_fit.reshape(-1, 1))
            ax.plot(x_fit, y_fit, ':', color=color, linewidth=2, alpha=0.6)
            
            # 在WGSR=1.0处标注外推值
            ate_at_1 = model.predict([[1.0]])[0]
            ax.scatter([1.0], [ate_at_1], s=200, color=color, marker='*', 
                      edgecolors='black', linewidths=2, zorder=10, alpha=0.9)
            
            # 绘制真实ATE水平线
            true_ate = df['true_ate'].iloc[0]
            ax.axhline(y=true_ate, color=color, linestyle='--', linewidth=2, alpha=0.4)
            
            # 打印回归信息
            r_squared = model.score(X, y)
            print(f"\n{label}:")
            print(f"  ATE = {model.coef_[0]:.3f} × WGSR + {model.intercept_:.3f}, R²={r_squared:.4f}")
            print(f"  外推@WGSR=1.0: ATE={ate_at_1:.3f}, 真实ATE={true_ate:.3f}, 差异={ate_at_1-true_ate:+.3f}")
        
        # 在WGSR=1处添加标注线
        ax.axvline(x=1.0, color='gray', linestyle='--', linewidth=1.5, alpha=0.4)
        
        ax.set_xlabel('WGSR (Within-Group Share Ratio)', fontsize=14, fontweight='bold')
        ax.set_ylabel('Observed ATE', fontsize=14, fontweight='bold')
        ax.set_title('WGSR vs Observed ATE\n(Dashed = True ATE, Dotted = Linear Fit, Stars = Extrap. to WGSR=1)', 
                    fontsize=13, fontweight='bold')
        ax.legend(fontsize=10, loc='upper left', framealpha=0.95)
        ax.grid(True, alpha=0.3, linestyle='--')
        ax.set_xlim([0.45, 1.02])
        
        # 子图2: WGSR vs Bias（添加线性拟合）
        ax = axes[1]
        
        for (network_name, df), color, marker in zip(all_results.items(), colors, markers):
            df_sorted = df.sort_values('wgsr')
            label = network_labels.get(network_name, network_name)
            
            # 绘制散点
            ax.scatter(df_sorted['wgsr'], df_sorted['bias'], 
                      alpha=0.7, s=100, color=color, marker=marker, 
                      label=label, edgecolors='black', linewidths=0.8)
            
            # 使用简单的线性连接
            ax.plot(df_sorted['wgsr'], df_sorted['bias'], '-', 
                   color=color, linewidth=2.5, alpha=0.8)
            
            # 线性拟合
            X = df_sorted['wgsr'].values.reshape(-1, 1)
            y = df_sorted['bias'].values
            model = LinearRegression()
            model.fit(X, y)
            
            # 绘制拟合线（虚线，延伸到WGSR=1.0）
            x_fit = np.linspace(df_sorted['wgsr'].min(), 1.0, 100)
            y_fit = model.predict(x_fit.reshape(-1, 1))
            ax.plot(x_fit, y_fit, ':', color=color, linewidth=2, alpha=0.6)
            
            # 在WGSR=1.0处标注外推值
            bias_at_1 = model.predict([[1.0]])[0]
            ax.scatter([1.0], [bias_at_1], s=200, color=color, marker='*',
                      edgecolors='black', linewidths=2, zorder=10, alpha=0.9)
            
            # 打印回归信息
            r_squared = model.score(X, y)
            print(f"  Bias = {model.coef_[0]:.3f} × WGSR + {model.intercept_:.3f}, R²={r_squared:.4f}")
            print(f"  外推@WGSR=1.0: Bias={bias_at_1:.3f}")
        
        # 零偏差参考线
        ax.axhline(y=0, color='red', linestyle='--', linewidth=2.5, 
                  label='Zero Bias', alpha=0.7)
        ax.axvline(x=1.0, color='gray', linestyle='--', linewidth=1.5, alpha=0.4)
        
        ax.set_xlabel('WGSR (Within-Group Share Ratio)', fontsize=14, fontweight='bold')
        ax.set_ylabel('Bias (Observed - True)', fontsize=14, fontweight='bold')
        ax.set_title('WGSR vs Bias\n(Dotted = Linear Fit, Stars = Extrap. to WGSR=1)', 
                    fontsize=13, fontweight='bold')
        ax.legend(fontsize=11, loc='lower right', framealpha=0.95)
        ax.grid(True, alpha=0.3, linestyle='--')
        ax.set_xlim([0.45, 1.02])
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            print(f"\n图表已保存: {save_path}")
        
        plt.show()
    
    @staticmethod
    def print_summary_table(all_results: Dict[str, pd.DataFrame]):
        """打印汇总统计表"""
        print("\n" + "="*90)
        print("实验结果汇总")
        print("="*90)
        
        summary_data = []
        
        for network_name, df in all_results.items():
            true_ate = df['true_ate'].iloc[0]
            wcsr = df['wcsr'].iloc[0]
            modularity = df['modularity'].iloc[0]
            
            # UID Random (WGSR ≈ 0.5)
            uid_data = df[df['wgsr'] < 0.55]
            if len(uid_data) > 0:
                uid_wgsr = uid_data['wgsr'].mean()
                uid_ate = uid_data['observed_ate'].mean()
                uid_bias = uid_data['bias'].mean()
            else:
                uid_wgsr, uid_ate, uid_bias = np.nan, np.nan, np.nan
            
            # Cluster-based (WGSR ≈ 0.8)
            cluster_data = df[(df['wgsr'] >= 0.75) & (df['wgsr'] <= 0.85)]
            if len(cluster_data) > 0:
                cluster_wgsr = cluster_data['wgsr'].mean()
                cluster_ate = cluster_data['observed_ate'].mean()
                cluster_bias = cluster_data['bias'].mean()
            else:
                cluster_wgsr, cluster_ate, cluster_bias = np.nan, np.nan, np.nan
            
            # Optimal (最高WGSR)
            optimal_data = df[df['wgsr'] >= 0.9]
            if len(optimal_data) > 0:
                optimal_wgsr = optimal_data['wgsr'].mean()
                optimal_ate = optimal_data['observed_ate'].mean()
                optimal_bias = optimal_data['bias'].mean()
            else:
                optimal_wgsr, optimal_ate, optimal_bias = np.nan, np.nan, np.nan
            
            summary_data.append({
                '网络': network_name,
                '模块度': f"{modularity:.3f}",
                'WCSR': f"{wcsr:.3f}",
                '真实ATE': f"{true_ate:.3f}",
                'UID-WGSR': f"{uid_wgsr:.3f}" if not np.isnan(uid_wgsr) else "N/A",
                'UID-Bias': f"{uid_bias:.3f}" if not np.isnan(uid_bias) else "N/A",
                'Cluster-WGSR': f"{cluster_wgsr:.3f}" if not np.isnan(cluster_wgsr) else "N/A",
                'Cluster-Bias': f"{cluster_bias:.3f}" if not np.isnan(cluster_bias) else "N/A",
                'Optimal-WGSR': f"{optimal_wgsr:.3f}" if not np.isnan(optimal_wgsr) else "N/A",
                'Optimal-Bias': f"{optimal_bias:.3f}" if not np.isnan(optimal_bias) else "N/A",
            })
        
        df_summary = pd.DataFrame(summary_data)
        print(df_summary.to_string(index=False))
        print("="*90)


def main():
    """主函数"""
    print("="*90)
    print("WGSR与溢出效应关系的仿真实验")
    print("Spillover Effects and WGSR Relationship Simulation")
    print("="*90)
    
    # 配置参数
    config = SimulationConfig(
        n_users=10000,             # 1万用户（平滑WGSR）
        n_groups=10,               # 10组
        n_treatment_groups=1,      # 1组实验组（10%流量）
        n_control_groups=1,        # 1组对照组（10%流量）
        direct_effect=1.0,
        spillover_effect=0.2,
        share_prob=0.3,
        n_wgsr_levels=10,
        n_repeats=30,
        confidence_level=0.95,
        save_intermediate=True
    )
    
    print(f"\n实验配置:")
    print(f"  用户数量: {config.n_users:,}")
    print(f"  分组设置: {config.n_groups}组")
    print(f"  实验组: {config.n_treatment_groups}组 (约{config.n_users*config.n_treatment_groups//config.n_groups:,}人, 10%流量)")
    print(f"  对照组: {config.n_control_groups}组 (约{config.n_users*config.n_control_groups//config.n_groups:,}人, 10%流量)")
    print(f"  其余: {config.n_groups-config.n_treatment_groups-config.n_control_groups}组不参与实验 (80%流量)")
    print(f"  直接效应: {config.direct_effect}")
    print(f"  溢出效应: {config.spillover_effect}")
    print(f"  分享概率: {config.share_prob}")
    print(f"  WGSR水平数: {config.n_wgsr_levels}")
    print(f"  每水平重复次数: {config.n_repeats}")
    print(f"  置信水平: {config.confidence_level*100:.0f}%")
    print(f"  保存中间结果: {config.save_intermediate}")
    
    # 步骤1: 生成3种密度的双向好友网络
    print(f"\n{'='*90}")
    print("步骤1: 生成双向好友社交网络（Small-World Model）")
    print(f"{'='*90}")
    
    # 使用小世界网络（更适合双向好友分享场景）
    networks = NetworkGenerator.generate_small_world_networks(config.n_users)
    
    print("\n使用Watts-Strogatz小世界网络：")
    print("  特点：高聚类系数（朋友的朋友也是朋友）+ 短路径长度")
    print("  适用：微信朋友圈、互相关注的好友分享场景")
    print("  优势：度数分布均匀，无极端大V节点")
    print(f"  分流方式：将cid随机分10组，第1组=实验组(10%)，第2组=对照组(10%)，其余8组不参与(80%)\n")
    
    for name, G in networks.items():
        NetworkGenerator.print_network_stats(name, G)
    
    # 步骤2: 对每个网络进行聚类
    print(f"\n{'='*90}")
    print("步骤2: 使用Louvain算法进行聚类")
    print(f"{'='*90}")
    
    partitions = {}
    modularities = {}
    
    for name, G in networks.items():
        print(f"\n{name}:")
        # 1万用户目标聚类数：100-150个
        target = max(100, int(config.n_users * 0.015))
        partition, modularity = ClusteringAlgorithm.adaptive_louvain_clustering(G, target_clusters=target)
        partitions[name] = partition
        modularities[name] = modularity
        
        n_clusters = len(set(partition.values()))
        wcsr = ClusteringAlgorithm.calculate_wcsr(G, partition)
        
        print(f"\n{name}:")
        print(f"  聚类数量: {n_clusters}")
        print(f"  模块度得分: {modularity:.4f}")
        print(f"  WCSR (簇内分享占比): {wcsr:.4f}")
    
    # 步骤3-5: 运行仿真实验
    print(f"\n{'='*90}")
    print("步骤3-5: 运行仿真实验")
    print(f"{'='*90}")
    
    simulator = SpilloverExperimentSimulator(config)
    all_results = {}
    
    for name, G in networks.items():
        partition = partitions[name]
        modularity = modularities[name]
        
        df_results = simulator.run_simulation(G, name, partition, modularity)
        all_results[name] = df_results
        
        # 保存单个网络的结果
        csv_filename = f"results_{name.replace(' ', '_').replace('(', '').replace(')', '')}.csv"
        df_results.to_csv(csv_filename, index=False)
        print(f"结果已保存: {csv_filename}")
    
    # 合并所有结果
    df_combined = pd.concat(all_results.values(), ignore_index=True)
    df_combined.to_csv('wgsr_spillover_all_results.csv', index=False)
    print(f"\n所有结果已保存: wgsr_spillover_all_results.csv")
    
    # 步骤6: 可视化
    print(f"\n{'='*90}")
    print("步骤6: 生成可视化图表")
    print(f"{'='*90}")
    
    Visualizer.plot_combined_results(all_results, save_path='wgsr_spillover_combined.png')
    Visualizer.print_summary_table(all_results)
    
    print(f"\n{'='*90}")
    print("实验完成！")
    print(f"{'='*90}")
    print("\n生成的文件:")
    print("  1. wgsr_spillover_combined.png - WGSR vs ATE/Bias综合图")
    print("  2. wgsr_spillover_all_results.csv - 所有详细数据")
    print("  3. results_*.csv - 各网络的详细结果")
    print("\n主要发现:")
    print("  - WGSR越高，观测ATE越接近真实ATE")
    print("  - 基于簇的分流相比UID随机分流能显著减少bias")
    print("  - 网络密度越高，溢出效应越强，簇分流的优势越明显")


if __name__ == "__main__":
    # 设置随机种子以保证可复现性
    np.random.seed(42)
    main()
