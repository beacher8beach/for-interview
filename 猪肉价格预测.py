#%%
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.svm import SVR
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import TimeSeriesSplit
import warnings
warnings.filterwarnings('ignore')

# 设置中文字体支持
plt.rcParams['font.sans-serif'] = ['SimHei']
plt.rcParams['axes.unicode_minus'] = False

#%%
def main():
    # 读取数据
    df = pd.read_excel('C:/Users/25177/Desktop/code/python/猪肉价格/完整猪肉价格.xlsx')
    df = df[['年份', '月份', '生猪收购价(元/公斤)', '白条肉出厂价(元/公斤)']]
    
    # 创建日期列并设为索引
    df['日期'] = pd.to_datetime(df['年份'].astype(str) + '-' + df['月份'].astype(str) + '-01')
    df = df.sort_values('日期').set_index('日期')
    df = df.drop(columns=['年份', '月份'])
    
    # 特征工程函数（避免数据泄露）
    def create_features(df, target_col):
        """创建时间序列特征"""
        df = df.copy()
        
        # 仅使用历史数据创建滞后特征
        for lag in [1, 2, 3, 6, 12]:  # 增加长期滞后特征
            df[f'{target_col}_lag{lag}'] = df[target_col].shift(lag)
        
        # 仅使用历史数据创建移动平均
        windows = [3, 6, 12]  # 多时间尺度
        for window in windows:
            df[f'{target_col}_ma{window}'] = df[target_col].shift(1).rolling(window=window, min_periods=1).mean()
        
        # 时间特征（周期性编码）
        df['month_sin'] = np.sin(2 * np.pi * df.index.month / 12)
        df['month_cos'] = np.cos(2 * np.pi * df.index.month / 12)
        df['quarter_sin'] = np.sin(2 * np.pi * df.index.quarter / 4)
        df['quarter_cos'] = np.cos(2 * np.pi * df.index.quarter / 4)
        df['year'] = df.index.year - df.index.year.min()  # 相对年份
        
        # 季节性特征
        df['is_q1'] = (df.index.month <= 3).astype(int)
        df['is_q2'] = ((df.index.month >= 4) & (df.index.month <= 6)).astype(int)
        
        # 变化率特征
        df['mom_change'] = df[target_col].pct_change(periods=1)  # 环比
        df['yoy_change'] = df[target_col] / df[target_col].shift(12) - 1  # 同比
        
        return df.dropna()
    
    # 安全特征工程函数（避免数据泄露）
    def create_features_safe(historical_data, current_data, target_col):
        """使用历史数据为当前数据创建特征"""
        combined = pd.concat([historical_data, current_data])
        features = create_features(combined, target_col)
        return features.loc[current_data.index]
    
    # 时间序列交叉验证评估
    def time_series_cv_evaluation(model, X, y, n_splits=5):
        """时间序列交叉验证评估模型"""
        tscv = TimeSeriesSplit(n_splits=n_splits)
        scores = {'mae': [], 'rmse': [], 'r2': []}
        
        for train_idx, test_idx in tscv.split(X):
            X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
            y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]
            
            # 标准化（仅使用训练集）
            scaler = StandardScaler()
            X_train_scaled = scaler.fit_transform(X_train)
            X_test_scaled = scaler.transform(X_test)
            
            # 训练和预测
            model.fit(X_train_scaled, y_train)
            y_pred = model.predict(X_test_scaled)
            
            # 计算指标
            scores['mae'].append(mean_absolute_error(y_test, y_pred))
            scores['rmse'].append(np.sqrt(mean_squared_error(y_test, y_pred)))
            scores['r2'].append(r2_score(y_test, y_pred))
        
        # 计算平均指标
        avg_scores = {k: np.mean(v) for k, v in scores.items()}
        std_scores = {k: np.std(v) for k, v in scores.items()}
        return avg_scores, std_scores
    
    # 模型训练与评估函数
    def train_and_evaluate(models, X_train, y_train, X_test, y_test):
        """训练模型并评估性能"""
        results = {}
        for name, model in models.items():
            # 训练模型
            model.fit(X_train, y_train)
            
            # 预测
            y_pred = model.predict(X_test)
            
            # 计算指标
            mse = mean_squared_error(y_test, y_pred)
            mae = mean_absolute_error(y_test, y_pred)
            rmse = np.sqrt(mse)
            r2 = r2_score(y_test, y_pred)
            
            results[name] = {
                'model': model,
                'mse': mse,
                'mae': mae,
                'rmse': rmse,
                'r2': r2,
                'predictions': y_pred
            }
            
            print(f"{name} 模型评估:")
            print(f"  MSE: {mse:.4f}")
            print(f"  MAE: {mae:.4f}")
            print(f"  RMSE: {rmse:.4f}")
            print(f"  R²: {r2:.4f}")
            print("-" * 50)
        
        return results
    
    # 对每个价格指标进行预测
    for target_col in ['生猪收购价(元/公斤)']:  # , '白条肉出厂价(元/公斤)'
        print(f"\n{'='*50}")
        print(f"开始处理: {target_col}")
        print(f"{'='*50}")
        
        # 划分训练集和测试集（按时间顺序）
        split_date = '2024-08-01'  # 测试集开始日期
        train = df.loc[df.index < split_date]
        test = df.loc[df.index >= split_date]
        
        # 创建特征（避免数据泄露）
        train_feat = create_features(train, target_col)
        
        # 为测试集安全创建特征（使用历史数据）
        test_feat = create_features_safe(train, test, target_col)
        
        # 准备数据
        X_train = train_feat.drop(columns=[target_col])
        y_train = train_feat[target_col]
        X_test = test_feat.drop(columns=[target_col])
        y_test = test_feat[target_col]
        
        # 特征标准化
        scaler = StandardScaler()
        X_train_scaled = scaler.fit_transform(X_train)
        X_test_scaled = scaler.transform(X_test)
        
        print(f"训练集大小: {X_train.shape}, 测试集大小: {X_test.shape}")
        print(f"特征数量: {X_train.shape[1]}")
        
        # 定义模型
        models = {
            'RandomForest': RandomForestRegressor(n_estimators=200, max_depth=10, random_state=42),
            'GradientBoosting': GradientBoostingRegressor(n_estimators=150, learning_rate=0.1, max_depth=5, random_state=42),
            'SVR': SVR(kernel='rbf', C=10, gamma=0.01),
            'LinearRegression': LinearRegression()
        }
        
        # 使用时间序列交叉验证评估模型
        print("\n=== 时间序列交叉验证结果 ===")
        cv_results = {}
        for name, model in models.items():
            avg_scores, std_scores = time_series_cv_evaluation(model, X_train, y_train)
            cv_results[name] = avg_scores
            print(f"{name} CV评估:")
            print(f"  平均MAE: {avg_scores['mae']:.4f} (±{std_scores['mae']:.4f})")
            print(f"  平均RMSE: {avg_scores['rmse']:.4f} (±{std_scores['rmse']:.4f})")
            print(f"  平均R²: {avg_scores['r2']:.4f} (±{std_scores['r2']:.4f})")
        
        # 在完整训练集上训练和评估模型
        print("\n=== 测试集评估 ===")
        results = train_and_evaluate(models, X_train_scaled, y_train, X_test_scaled, y_test)
        
        # 选择最佳模型（基于交叉验证的RMSE）
        best_model_name = min(cv_results, key=lambda x: cv_results[x]['rmse'])
        best_model = results[best_model_name]
        print(f"\n🎯 最佳模型: {best_model_name} (基于交叉验证)")
        print(f"测试集RMSE: {best_model['rmse']:.4f}")
        print(f"测试集R²: {best_model['r2']:.4f}")
        
        # 创建结果DataFrame
        result_df = pd.DataFrame({
            '日期': test_feat.index,
            '实际价格': y_test.values,
            '预测价格': best_model['predictions'],
            '绝对误差': np.abs(y_test.values - best_model['predictions'])
        })
        
        print(f"\n{target_col} 预测结果详情:")
        print(result_df.round(2))
        
        # 可视化结果
        plt.figure(figsize=(14, 7))
        
        # 价格曲线
        plt.subplot(2, 1, 1)
        plt.plot(train.index, train[target_col], 'b-', label='训练数据')
        plt.plot(test.index, test[target_col], 'go-', label='实际价格')
        plt.plot(result_df['日期'], result_df['预测价格'], 'rs--', label='预测价格')
        
        # 添加误差线
        for i, row in result_df.iterrows():
            plt.plot([row['日期'], row['日期']], [row['实际价格'], row['预测价格']], 'r-', alpha=0.3)
        
        plt.title(f'{target_col}预测结果 ({best_model_name}模型)')
        plt.xlabel('日期')
        plt.ylabel('价格 (元/公斤)')
        plt.legend()
        plt.grid(True, alpha=0.3)
        
        # 误差分布
        plt.subplot(2, 1, 2)
        errors = result_df['绝对误差']
        plt.bar(result_df['日期'], errors, color='orange', alpha=0.7)
        plt.axhline(y=errors.mean(), color='r', linestyle='--', label=f'平均误差: {errors.mean():.2f}')
        plt.title('预测误差分布')
        plt.xlabel('日期')
        plt.ylabel('绝对误差')
        plt.legend()
        plt.grid(True, alpha=0.3)
        
        plt.tight_layout()
        plt.show()
        
        # 残差分析
        residuals = y_test.values - best_model['predictions']
        plt.figure(figsize=(10, 6))
        plt.scatter(best_model['predictions'], residuals, alpha=0.7)
        plt.axhline(y=0, color='r', linestyle='--')
        plt.title('残差分析')
        plt.xlabel('预测值')
        plt.ylabel('残差 (实际值 - 预测值)')
        plt.grid(True, alpha=0.3)
        plt.show()

if __name__ == "__main__":
    main()
# %%
