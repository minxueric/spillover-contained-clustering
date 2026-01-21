"""
大规模实验结果分析脚本
Analysis Script for Large-scale WGSR Experiment Results
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
import os

# 设置样式
sns.set_style("whitegrid")
plt.rcParams['font.sans-serif'] = ['Arial']
plt.rcParams['font.size'] = 11

class ResultAnalyzer:
    """结果分析器"""
    
    def __init__(self, results_dir='intermediate_results'):
        self.results_dir = results_dir
        self.networks = ['Low_Density_d4', 'Medium_Density_d10', 'High_Density_d20']
    
    def analyze_clustering_quality(self):
        """分析聚类质量"""
        print("="*90)
        print("聚类质量分析")
        print("="*90)
        
        for network in self.networks:
            cluster_file = f"{self.results_dir}/{network}/clustering.csv"
            if not os.path.exists(cluster_file):
                print(f"\n⚠️ {network}: 文件不存在")
                continue
            
            df = pd.read_csv(cluster_file)
            cluster_sizes = df.groupby('cluster_id').size()
            
            print(f"\n{network}:")
            print(f"  总用户数: {len(df):,}")
            print(f"  聚类数量: {len(cluster_sizes)}")
            print(f"  平均簇大小: {cluster_sizes.mean():.1f}人")
            print(f"  中位数簇大小: {cluster_sizes.median():.0f}人")
            print(f"  最大簇: {cluster_sizes.max()}人")
            print(f"  最小簇: {cluster_sizes.min()}人")
            print(f"  标准差: {cluster_sizes.std():.1f}人")
            print(f"  变异系数: {cluster_sizes.std()/cluster_sizes.mean()*100:.1f}%")
            
            # 簇大小分布
            print(f"\n  簇大小分布:")
            print(f"    <50人: {(cluster_sizes < 50).sum()}个 ({(cluster_sizes < 50).sum()/len(cluster_sizes)*100:.1f}%)")
            print(f"    50-100人: {((cluster_sizes >= 50) & (cluster_sizes < 100)).sum()}个")
            print(f"    100-200人: {((cluster_sizes >= 100) & (cluster_sizes < 200)).sum()}个")
            print(f"    200-500人: {((cluster_sizes >= 200) & (cluster_sizes < 500)).sum()}个")
            print(f"    >500人: {(cluster_sizes >= 500).sum()}个")
    
    def analyze_confidence_intervals(self):
        """分析置信区间"""
        print("\n" + "="*90)
        print("置信区间分析")
        print("="*90)
        
        for network in self.networks:
            summary_file = f"{self.results_dir}/{network}/summary_results.csv"
            if not os.path.exists(summary_file):
                print(f"\n⚠️ {network}: 文件不存在")
                continue
            
            df = pd.read_csv(summary_file)
            
            print(f"\n{network}:")
            print(f"  平均CI宽度: {df['ate_ci_width'].mean():.5f}")
            print(f"  最大CI宽度: {df['ate_ci_width'].max():.5f}")
            print(f"  最小CI宽度: {df['ate_ci_width'].min():.5f}")
            print(f"  CI宽度标准差: {df['ate_ci_width'].std():.5f}")
            
            # 对比不同WGSR的CI宽度
            low_wgsr = df[df['wgsr'] < 0.6]
            high_wgsr = df[df['wgsr'] > 0.9]
            
            if len(low_wgsr) > 0 and len(high_wgsr) > 0:
                print(f"\n  低WGSR(<0.6):")
                print(f"    平均CI宽度: {low_wgsr['ate_ci_width'].mean():.5f}")
                print(f"    平均ATE: {low_wgsr['observed_ate'].mean():.4f}")
                
                print(f"  高WGSR(>0.9):")
                print(f"    平均CI宽度: {high_wgsr['ate_ci_width'].mean():.5f}")
                print(f"    平均ATE: {high_wgsr['observed_ate'].mean():.4f}")
                
                # CI宽度是否有差异？
                ci_change = (high_wgsr['ate_ci_width'].mean() - low_wgsr['ate_ci_width'].mean()) / low_wgsr['ate_ci_width'].mean() * 100
                print(f"  CI宽度变化: {ci_change:+.1f}%")
    
    def statistical_significance_test(self):
        """统计显著性检验"""
        print("\n" + "="*90)
        print("统计显著性检验")
        print("="*90)
        
        for network in self.networks:
            detail_file = f"{self.results_dir}/{network}/detailed_results.csv"
            if not os.path.exists(detail_file):
                continue
            
            df = pd.read_csv(detail_file)
            
            print(f"\n{network}:")
            
            # UID分流 vs 簇分流
            uid_data = df[df['wgsr'] < 0.55]
            cluster_data = df[df['wgsr'] > 0.90]
            
            if len(uid_data) > 0 and len(cluster_data) > 0:
                # t检验
                t_stat, p_val = stats.ttest_ind(uid_data['observed_ate'], cluster_data['observed_ate'])
                
                # 效应量（Cohen's d）
                n1, n2 = len(uid_data), len(cluster_data)
                var1, var2 = np.var(uid_data['observed_ate'], ddof=1), np.var(cluster_data['observed_ate'], ddof=1)
                pooled_std = np.sqrt(((n1-1)*var1 + (n2-1)*var2) / (n1+n2-2))
                cohens_d = (cluster_data['observed_ate'].mean() - uid_data['observed_ate'].mean()) / pooled_std
                
                print(f"  UID分流 (WGSR<0.55, n={len(uid_data)}):")
                print(f"    平均ATE: {uid_data['observed_ate'].mean():.4f} ± {uid_data['observed_ate'].std():.4f}")
                print(f"    95% CI: [{uid_data['observed_ate'].mean() - 1.96*uid_data['observed_ate'].std()/np.sqrt(len(uid_data)):.4f}, {uid_data['observed_ate'].mean() + 1.96*uid_data['observed_ate'].std()/np.sqrt(len(uid_data)):.4f}]")
                
                print(f"\n  簇分流 (WGSR>0.90, n={len(cluster_data)}):")
                print(f"    平均ATE: {cluster_data['observed_ate'].mean():.4f} ± {cluster_data['observed_ate'].std():.4f}")
                print(f"    95% CI: [{cluster_data['observed_ate'].mean() - 1.96*cluster_data['observed_ate'].std()/np.sqrt(len(cluster_data)):.4f}, {cluster_data['observed_ate'].mean() + 1.96*cluster_data['observed_ate'].std()/np.sqrt(len(cluster_data)):.4f}]")
                
                print(f"\n  统计检验:")
                print(f"    ATE差异: {cluster_data['observed_ate'].mean() - uid_data['observed_ate'].mean():+.4f}")
                print(f"    t统计量: {t_stat:.2f}")
                print(f"    p值: {p_val:.2e}")
                print(f"    显著性: {'***' if p_val < 0.001 else '**' if p_val < 0.01 else '*' if p_val < 0.05 else 'n.s.'}")
                print(f"    Cohen's d: {cohens_d:.3f} ({'Large' if abs(cohens_d) > 0.8 else 'Medium' if abs(cohens_d) > 0.5 else 'Small'})")
    
    def regression_analysis(self):
        """回归分析：WGSR vs Bias"""
        print("\n" + "="*90)
        print("回归分析：WGSR vs Bias")
        print("="*90)
        
        from sklearn.linear_model import LinearRegression
        
        for network in self.networks:
            summary_file = f"{self.results_dir}/{network}/summary_results.csv"
            if not os.path.exists(summary_file):
                continue
            
            df = pd.read_csv(summary_file)
            
            X = df[['wgsr']].values
            y = df['bias'].values
            
            # 线性回归
            model = LinearRegression()
            model.fit(X, y)
            
            r_squared = model.score(X, y)
            slope = model.coef_[0]
            intercept = model.intercept_
            
            # 预测WGSR=1.0时的Bias
            predicted_bias_at_1 = slope * 1.0 + intercept
            
            print(f"\n{network}:")
            print(f"  回归方程: Bias = {slope:.3f} × WGSR + {intercept:.3f}")
            print(f"  R²: {r_squared:.4f}")
            print(f"  WGSR每提升0.1，Bias改善: {abs(slope*0.1):.4f}")
            print(f"  外推到WGSR=1.0时的Bias: {predicted_bias_at_1:.4f}")
            
            # 相关性检验
            corr, p_val = stats.pearsonr(df['wgsr'], df['bias'])
            print(f"  Pearson相关系数: {corr:.4f} (p={p_val:.2e})")
    
    def plot_cluster_size_distribution(self, save_dir='analysis_plots'):
        """绘制簇大小分布图"""
        os.makedirs(save_dir, exist_ok=True)
        
        fig, axes = plt.subplots(1, 3, figsize=(18, 5))
        
        for idx, network in enumerate(self.networks):
            cluster_file = f"{self.results_dir}/{network}/clustering.csv"
            if not os.path.exists(cluster_file):
                continue
            
            df = pd.read_csv(cluster_file)
            cluster_sizes = df.groupby('cluster_id').size()
            
            ax = axes[idx]
            ax.hist(cluster_sizes, bins=50, edgecolor='black', alpha=0.7)
            ax.axvline(cluster_sizes.mean(), color='red', linestyle='--', 
                      linewidth=2, label=f'Mean={cluster_sizes.mean():.0f}')
            ax.axvline(cluster_sizes.median(), color='green', linestyle='--', 
                      linewidth=2, label=f'Median={cluster_sizes.median():.0f}')
            ax.set_xlabel('Cluster Size', fontweight='bold')
            ax.set_ylabel('Frequency', fontweight='bold')
            ax.set_title(network.replace('_', ' '), fontweight='bold')
            ax.legend()
            ax.grid(True, alpha=0.3)
        
        plt.tight_layout()
        plt.savefig(f'{save_dir}/cluster_size_distribution.png', dpi=300, bbox_inches='tight')
        print(f"\n✓ 簇大小分布图已保存: {save_dir}/cluster_size_distribution.png")
        plt.close()
    
    def plot_confidence_intervals(self, save_dir='analysis_plots'):
        """绘制带置信区间的图表"""
        os.makedirs(save_dir, exist_ok=True)
        
        fig, axes = plt.subplots(1, 2, figsize=(16, 6))
        
        colors = ['#FF8C00', '#2E8B57', '#9370DB']
        labels = {
            'Low_Density_d4': 'Low Density (d≈4)',
            'Medium_Density_d10': 'Medium Density (d≈10)',
            'High_Density_d20': 'High Density (d≈20)'
        }
        
        # 左图：WGSR vs ATE with CI
        ax = axes[0]
        for network, color in zip(self.networks, colors):
            summary_file = f"{self.results_dir}/{network}/summary_results.csv"
            if not os.path.exists(summary_file):
                continue
            
            df = pd.read_csv(summary_file)
            label = labels.get(network, network)
            
            # 绘制误差棒
            ax.errorbar(df['wgsr'], df['observed_ate'],
                       yerr=[df['observed_ate'] - df['ate_ci_lower'],
                             df['ate_ci_upper'] - df['observed_ate']],
                       fmt='o-', color=color, linewidth=2.5, markersize=8,
                       capsize=5, capthick=2, alpha=0.8, label=label)
            
            # 真实ATE线
            true_ate = df['true_ate'].iloc[0]
            ax.axhline(y=true_ate, color=color, linestyle='--', linewidth=1.5, alpha=0.5)
        
        ax.axvline(x=1.0, color='gray', linestyle='--', linewidth=1.5, alpha=0.4)
        ax.set_xlabel('WGSR (Within-Group Share Ratio)', fontsize=13, fontweight='bold')
        ax.set_ylabel('Observed ATE', fontsize=13, fontweight='bold')
        ax.set_title('WGSR vs ATE with 95% Confidence Intervals', fontsize=14, fontweight='bold')
        ax.legend(fontsize=11, loc='upper left')
        ax.grid(True, alpha=0.3, linestyle='--')
        ax.set_xlim([0.35, 1.02])
        
        # 右图：CI宽度 vs WGSR
        ax = axes[1]
        for network, color in zip(self.networks, colors):
            summary_file = f"{self.results_dir}/{network}/summary_results.csv"
            if not os.path.exists(summary_file):
                continue
            
            df = pd.read_csv(summary_file)
            label = labels.get(network, network)
            
            ax.plot(df['wgsr'], df['ate_ci_width'], 'o-', 
                   color=color, linewidth=2.5, markersize=8, alpha=0.8, label=label)
        
        ax.set_xlabel('WGSR', fontsize=13, fontweight='bold')
        ax.set_ylabel('Confidence Interval Width', fontsize=13, fontweight='bold')
        ax.set_title('WGSR vs CI Width (Narrower is Better)', fontsize=14, fontweight='bold')
        ax.legend(fontsize=11)
        ax.grid(True, alpha=0.3, linestyle='--')
        ax.set_xlim([0.35, 1.02])
        
        plt.tight_layout()
        plt.savefig(f'{save_dir}/ate_with_confidence_intervals.png', dpi=300, bbox_inches='tight')
        print(f"✓ 置信区间图已保存: {save_dir}/ate_with_confidence_intervals.png")
        plt.close()
    
    def export_latex_table(self):
        """导出LaTeX格式表格"""
        print("\n" + "="*90)
        print("LaTeX表格生成")
        print("="*90)
        
        data = []
        
        for network in self.networks:
            summary_file = f"{self.results_dir}/{network}/summary_results.csv"
            if not os.path.exists(summary_file):
                continue
            
            df = pd.read_csv(summary_file)
            
            # UID分流
            uid_row = df[df['wgsr'] < 0.55].iloc[0] if len(df[df['wgsr'] < 0.55]) > 0 else None
            # 簇分流
            cluster_row = df[df['wgsr'] > 0.90].iloc[0] if len(df[df['wgsr'] > 0.90]) > 0 else None
            
            if uid_row is not None:
                data.append({
                    'Network': network.replace('_', ' '),
                    'Method': 'UID Random',
                    'WGSR': f"{uid_row['wgsr']:.3f}",
                    'ATE': f"{uid_row['observed_ate']:.3f}",
                    'CI': f"[{uid_row['ate_ci_lower']:.3f}, {uid_row['ate_ci_upper']:.3f}]",
                    'Bias': f"{uid_row['bias']:.3f}"
                })
            
            if cluster_row is not None:
                data.append({
                    'Network': network.replace('_', ' '),
                    'Method': 'Cluster-based',
                    'WGSR': f"{cluster_row['wgsr']:.3f}",
                    'ATE': f"{cluster_row['observed_ate']:.3f}",
                    'CI': f"[{cluster_row['ate_ci_lower']:.3f}, {cluster_row['ate_ci_upper']:.3f}]",
                    'Bias': f"{cluster_row['bias']:.3f}"
                })
        
        df_table = pd.DataFrame(data)
        
        # 导出为LaTeX
        latex_str = df_table.to_latex(index=False, escape=False)
        
        with open('results_table.tex', 'w') as f:
            f.write(latex_str)
        
        print("\n" + df_table.to_string(index=False))
        print(f"\n✓ LaTeX表格已保存: results_table.tex")
        
        return df_table
    
    def comprehensive_report(self):
        """生成综合报告"""
        print("\n" + "="*90)
        print("综合实验报告")
        print("="*90)
        
        print("\n## 1. 实验规模")
        print(f"  - 用户数: 100,000")
        print(f"  - 网络数: 3")
        print(f"  - WGSR水平: 10")
        print(f"  - 重复次数: 30")
        print(f"  - 总实验次数: 900")
        
        # 读取所有结果
        all_data = []
        for network in self.networks:
            summary_file = f"{self.results_dir}/{network}/summary_results.csv"
            if os.path.exists(summary_file):
                df = pd.read_csv(summary_file)
                all_data.append(df)
        
        if len(all_data) == 0:
            print("\n⚠️ 未找到结果文件")
            return
        
        df_all = pd.concat(all_data, ignore_index=True)
        
        print("\n## 2. 聚类质量")
        print(f"  - 平均模块度: {df_all['modularity'].mean():.4f}")
        print(f"  - 平均WCSR: {df_all['wcsr'].mean():.4f}")
        print(f"  - 平均聚类数: {df_all['n_clusters'].mean():.0f}")
        
        print("\n## 3. WGSR范围")
        print(f"  - 最小值: {df_all['wgsr'].min():.3f}")
        print(f"  - 最大值: {df_all['wgsr'].max():.3f}")
        print(f"  - 覆盖范围: {df_all['wgsr'].max() - df_all['wgsr'].min():.3f}")
        
        print("\n## 4. Bias统计")
        print(f"  - 平均Bias: {df_all['bias'].mean():.4f}")
        print(f"  - Bias范围: {df_all['bias'].min():.3f} 到 {df_all['bias'].max():.3f}")
        print(f"  - 最小Bias绝对值: {df_all['bias'].abs().min():.4f}")
        
        print("\n## 5. 置信区间")
        print(f"  - 平均CI宽度: {df_all['ate_ci_width'].mean():.5f}")
        print(f"  - 最窄CI: {df_all['ate_ci_width'].min():.5f}")
        print(f"  - 最宽CI: {df_all['ate_ci_width'].max():.5f}")
        print(f"  - 平均相对CI宽度: {(df_all['ate_ci_width']/df_all['observed_ate']).mean()*100:.2f}%")
        
        print("\n## 6. 关键发现")
        
        # 计算UID vs 簇分流的改善
        for network in self.networks:
            df_net = df_all[df_all['network'] == network]
            if len(df_net) == 0:
                continue
            
            uid = df_net[df_net['wgsr'] < 0.55]
            cluster = df_net[df_net['wgsr'] > 0.90]
            
            if len(uid) > 0 and len(cluster) > 0:
                bias_improvement = (abs(uid['bias'].mean()) - abs(cluster['bias'].mean())) / abs(uid['bias'].mean()) * 100
                print(f"\n  {network.replace('_', ' ')}:")
                print(f"    UID Bias: {uid['bias'].mean():.3f}")
                print(f"    簇分流 Bias: {cluster['bias'].mean():.3f}")
                print(f"    改善幅度: {bias_improvement:.1f}%")


def main():
    """主函数"""
    analyzer = ResultAnalyzer()
    
    print("="*90)
    print("大规模WGSR实验结果分析")
    print("Large-scale WGSR Experiment Result Analysis")
    print("="*90)
    
    # 1. 聚类质量分析
    analyzer.analyze_clustering_quality()
    
    # 2. 置信区间分析
    analyzer.analyze_confidence_intervals()
    
    # 3. 统计显著性检验
    analyzer.statistical_significance_test()
    
    # 4. 回归分析
    analyzer.regression_analysis()
    
    # 5. 绘图
    print("\n" + "="*90)
    print("生成分析图表")
    print("="*90)
    
    analyzer.plot_cluster_size_distribution()
    analyzer.plot_confidence_intervals()
    
    # 6. 导出表格
    analyzer.export_latex_table()
    
    # 7. 综合报告
    analyzer.comprehensive_report()
    
    print("\n" + "="*90)
    print("分析完成！")
    print("="*90)
    print("\n生成的文件:")
    print("  1. analysis_plots/cluster_size_distribution.png - 簇大小分布")
    print("  2. analysis_plots/ate_with_confidence_intervals.png - 带CI的ATE图")
    print("  3. results_table.tex - LaTeX表格")


if __name__ == "__main__":
    main()
