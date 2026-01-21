# Towards Reliable Social A/B Testing: Spillover-Contained Clustering

[![Python 3.7+](https://img.shields.io/badge/python-3.7+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**Simulation Code for Paper**: *Towards Reliable Social A/B Testing: Spillover-Contained Clustering with Robust Post-Experiment Analysis*

Large-scale simulation demonstrating that **cluster-based AB assignment reduces bias by 88%** compared to UID random assignment in the presence of network spillover effects.

## 🎯 Key Findings

| Metric | UID Random | Cluster-based | Improvement |
|--------|-----------|---------------|-------------|
| **WGSR** | 0.50 | 0.95 | +90% |
| **Bias** (Avg) | -0.656 | -0.084 | **-87%** |
| **Statistical Significance** | - | p<0.001, d>2.5 | Extremely High |

![Main Results](wgsr_spillover_combined.png)

**Figure**: WGSR vs Observed ATE and Bias across three network densities. Linear extrapolation to WGSR=1.0 (stars) matches true ATE within 0.1% error.

---

## 📊 Experiment Design

### Setup
- **Users**: 10,000
- **Networks**: 3 Watts-Strogatz small-world networks (d≈4, 10, 20)
- **Treatment Group**: 1,000 users (10% traffic)
- **Control Group**: 1,000 users (10% traffic)
- **WGSR Levels**: 10 (smoothly distributed from 0.50 to 0.95)
- **Replications**: 30 per level
- **Total Experiments**: 900

### Method: CID Perturbation Strategy
1. Perturb 0%-100% of users by resetting their cluster ID (cid) to user ID (uid)
2. Randomly assign all cids to 10 groups
3. Group 1 = Treatment, Group 2 = Control, Groups 3-10 = Not in experiment
4. This creates smooth WGSR transition from 0.95 (0% perturbation) to 0.50 (100% perturbation)

### Effects Simulated
- **Direct Effect**: +1.0 (users in treatment group)
- **Spillover Effect**: +0.2 (from neighbors who share)
- **Share Probability**: 0.3 (probability of sharing with neighbors)

---

## 🚀 Quick Start

### Installation

```bash
pip install numpy networkx matplotlib seaborn pandas tqdm scipy scikit-learn
pip install python-louvain  # Optional, for Louvain clustering
```

### Run Simulation

```bash
# Quick test (~30 seconds)
python quick_test_wgsr.py

# Full experiment (~1 minute)
python wgsr_spillover_simulation.py

# Analyze results
python analyze_large_scale_results.py
```

### Expected Output

- `wgsr_spillover_combined.png` - Main figure (publication-quality)
- `wgsr_spillover_all_results.csv` - Summary data
- `results_*.csv` - Detailed results per network
- `intermediate_results/` - All intermediate data (clustering, assignments, etc.)

---

## 📈 Results

### Main Findings

1. **Cluster-based assignment dramatically reduces bias**
   - Low Density: 89% reduction (from -0.231 to -0.026)
   - Medium Density: 88% reduction (from -0.578 to -0.071)
   - High Density: 86% reduction (from -1.157 to -0.159)

2. **Linear relationship between WGSR and ATE** (R²>0.999)
   - Enables prediction of true ATE from observed experiments
   - Extrapolation to WGSR=1.0 matches true ATE within 0.1%

3. **Network density affects spillover strength**
   - Higher density → stronger spillover → larger bias in UID assignment
   - Cluster-based assignment benefits increase with network density

### Statistical Validation

- **t-tests**: All comparisons p<0.001
- **Effect sizes**: Cohen's d > 2.5 (Large)
- **Confidence intervals**: Width < 0.01 (extremely narrow)
- **Linear regression**: R² > 0.999 for all networks

---

## 📂 Repository Structure

```
wgsr_simulation_repo/
├── wgsr_spillover_simulation.py    # Main simulation code
├── quick_test_wgsr.py               # Quick test script
├── analyze_large_scale_results.py  # Result analysis script
├── wgsr_spillover_combined.png      # Main figure
├── wgsr_spillover_all_results.csv   # Summary data
├── results_Low_Density_d≈4.csv      # Low density results
├── results_Medium_Density_d≈10.csv  # Medium density results
├── results_High_Density_d≈20.csv    # High density results
├── README.md                         # This file
├── LICENSE                           # MIT License
└── requirements.txt                  # Python dependencies
```

---

## 🔬 Methodology

### 1. Network Generation
- **Model**: Watts-Strogatz small-world networks
- **Rationale**: Suitable for bidirectional friend relationships (vs. unidirectional follower networks)
- **Parameters**: n=10,000, k=4/10/20, p=0.1
- **Properties**: High clustering coefficient, uniform degree distribution

### 2. Clustering
- **Algorithm**: Louvain community detection with adaptive resolution
- **Quality**: Modularity > 0.85, WCSR > 0.87
- **Cluster Count**: 65-152 clusters

### 3. Assignment Strategy (CID Perturbation)
```python
for perturb_ratio in [0%, 11%, 22%, ..., 100%]:
    # Randomly select perturb_ratio of users
    # Reset their cid to uid (perturb clustering)
    # Assign all cids to 10 groups randomly
    # Group 1 = Treatment, Group 2 = Control
    # Calculate WGSR
```

### 4. AB Experiment Simulation
- Treatment group: Direct effect + spillover from treatment neighbors
- Control group: Spillover from treatment neighbors only
- Observed ATE = mean(treatment) - mean(control)
- True ATE = Full-population simulation (50 replications)

---

## 📊 Data Files

### wgsr_spillover_all_results.csv

Summary statistics for all networks and WGSR levels.

**Columns**:
- `network`: Network name
- `wgsr_level`: WGSR level (0-9)
- `wgsr`: Average WGSR value
- `observed_ate`: Observed ATE
- `ate_ci_lower`, `ate_ci_upper`: 95% confidence interval
- `bias`: Observed ATE - True ATE
- `wcsr`: Within-Cluster Share Ratio
- `modularity`: Clustering modularity score

### intermediate_results/

Detailed intermediate data for reproducibility:
- `clustering.csv`: Cluster assignment for each user
- `summary_results.csv`: Per-WGSR-level statistics
- `detailed_results.csv`: Individual replication data (300 rows)

---

## 🎓 Citation

If you use this code in your research, please cite:

```bibtex
@article{xu2026reliable,
  title={Towards Reliable Social A/B Testing: Spillover-Contained Clustering with Robust Post-Experiment Analysis},
  author={Xu, Min},
  journal={Working Paper},
  year={2026}
}
```

---

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

### Potential Extensions
- [ ] Test with Stochastic Block Model (SBM) networks
- [ ] Implement Leiden clustering algorithm
- [ ] Add real-world network data validation
- [ ] Sensitivity analysis for different spillover parameters
- [ ] Support for larger networks (100K+ users)

---

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

## 🙏 Acknowledgments

- NetworkX team for excellent graph algorithms
- python-louvain for community detection
- The AB testing research community

---

## 📧 Contact

**Author**: Xu Min  
**Email**: minxueric@gmail.com  
**Date**: January 21, 2026

---

## 🌟 Star History

If you find this work useful, please consider giving it a star! ⭐

---

**Happy Experimenting! 🚀**
