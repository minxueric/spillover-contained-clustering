"""
快速测试版本 - WGSR溢出效应仿真
用更小的参数快速验证代码逻辑
"""

import numpy as np
import sys
import os

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(__file__))

from wgsr_spillover_simulation import (
    SimulationConfig,
    NetworkGenerator,
    ClusteringAlgorithm,
    AssignmentStrategy,
    SpilloverExperimentSimulator,
    Visualizer
)

def quick_test():
    """快速测试"""
    print("="*70)
    print("快速测试 - WGSR溢出效应仿真")
    print("="*70)
    
    # 使用更小的参数进行快速测试
    config = SimulationConfig(
        n_users=1000,      # 减少用户数
        n_groups=10,
        direct_effect=1.0,
        spillover_effect=0.2,
        share_prob=0.3,
        n_wgsr_levels=5,   # 减少WGSR水平数
        n_repeats=10       # 减少重复次数
    )
    
    print(f"\n测试配置:")
    print(f"  用户数: {config.n_users}")
    print(f"  WGSR水平: {config.n_wgsr_levels}")
    print(f"  重复次数: {config.n_repeats}")
    
    # 只生成一个网络进行测试
    print(f"\n生成测试网络...")
    import networkx as nx
    G = nx.barabasi_albert_graph(config.n_users, m=5)
    
    NetworkGenerator.print_network_stats("测试网络", G)
    
    # 聚类
    print(f"\n运行Louvain聚类...")
    partition, modularity = ClusteringAlgorithm.louvain_clustering(G)
    n_clusters = len(set(partition.values()))
    wcsr = ClusteringAlgorithm.calculate_wcsr(G, partition)
    
    print(f"  聚类数: {n_clusters}")
    print(f"  模块度: {modularity:.4f}")
    print(f"  WCSR: {wcsr:.4f}")
    
    # 运行仿真
    print(f"\n运行仿真实验...")
    simulator = SpilloverExperimentSimulator(config)
    df_results = simulator.run_simulation(G, "测试网络", partition, modularity)
    
    print(f"\n仿真结果:")
    print(df_results[['wgsr', 'observed_ate', 'bias']].describe())
    
    # 保存结果
    df_results.to_csv('quick_test_results.csv', index=False)
    print(f"\n结果已保存: quick_test_results.csv")
    
    # 简单可视化
    print(f"\n生成可视化...")
    import matplotlib.pyplot as plt
    
    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    
    # 图1: WGSR vs 观测ATE
    ax = axes[0]
    df_sorted = df_results.sort_values('wgsr')
    ax.scatter(df_sorted['wgsr'], df_sorted['observed_ate'], alpha=0.7, s=100, 
              edgecolors='black', linewidths=0.8)
    ax.plot(df_sorted['wgsr'], df_sorted['observed_ate'], '-', linewidth=2.5)
    ax.axhline(y=df_sorted['true_ate'].iloc[0], color='red', linestyle='--', 
              linewidth=2, label=f"True ATE={df_sorted['true_ate'].iloc[0]:.3f}")
    ax.set_xlabel('WGSR (Within-Group Share Ratio)', fontsize=12, fontweight='bold')
    ax.set_ylabel('Observed ATE', fontsize=12, fontweight='bold')
    ax.set_title('WGSR vs Observed ATE', fontsize=13, fontweight='bold')
    ax.legend(fontsize=10)
    ax.grid(True, alpha=0.3, linestyle='--')
    
    # 图2: WGSR vs Bias
    ax = axes[1]
    ax.scatter(df_sorted['wgsr'], df_sorted['bias'], alpha=0.7, s=100, color='orange',
              edgecolors='black', linewidths=0.8)
    ax.plot(df_sorted['wgsr'], df_sorted['bias'], '-', linewidth=2.5, color='orange')
    ax.axhline(y=0, color='red', linestyle='--', linewidth=2, label='Zero Bias')
    ax.set_xlabel('WGSR (Within-Group Share Ratio)', fontsize=12, fontweight='bold')
    ax.set_ylabel('Bias (Observed - True)', fontsize=12, fontweight='bold')
    ax.set_title('WGSR vs Bias', fontsize=13, fontweight='bold')
    ax.legend(fontsize=10)
    ax.grid(True, alpha=0.3, linestyle='--')
    
    plt.tight_layout()
    plt.savefig('quick_test_plot.png', dpi=150, bbox_inches='tight')
    print(f"图表已保存: quick_test_plot.png")
    plt.close()
    
    print(f"\n{'='*70}")
    print("快速测试完成！")
    print("="*70)
    print("\n主要发现:")
    print(f"  WGSR范围: {df_results['wgsr'].min():.3f} - {df_results['wgsr'].max():.3f}")
    print(f"  Bias范围: {df_results['bias'].min():.3f} - {df_results['bias'].max():.3f}")
    print(f"  观测ATE范围: {df_results['observed_ate'].min():.3f} - {df_results['observed_ate'].max():.3f}")
    
    # 验证预期：WGSR越高，Bias绝对值越小
    low_wgsr = df_results[df_results['wgsr'] < 0.6]
    high_wgsr = df_results[df_results['wgsr'] > 0.8]
    
    if len(low_wgsr) > 0 and len(high_wgsr) > 0:
        low_bias = low_wgsr['bias'].abs().mean()
        high_bias = high_wgsr['bias'].abs().mean()
        improvement = (low_bias - high_bias) / low_bias * 100
        
        print(f"\n验证结果:")
        print(f"  低WGSR(<0.6)的平均绝对Bias: {low_bias:.4f}")
        print(f"  高WGSR(>0.8)的平均绝对Bias: {high_bias:.4f}")
        print(f"  改善幅度: {improvement:.1f}%")
        
        if improvement > 0:
            print(f"  ✓ 验证通过：高WGSR确实减少了Bias！")
        else:
            print(f"  ✗ 警告：结果不符合预期，请检查代码逻辑")

if __name__ == "__main__":
    np.random.seed(42)
    quick_test()
