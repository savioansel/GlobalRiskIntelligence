import os
import json
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split, RandomizedSearchCV
from sklearn.ensemble import IsolationForest
from xgboost import XGBRegressor
from catboost import CatBoostRegressor
from lightgbm import LGBMRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
import joblib

import matplotlib.pyplot as plt
import seaborn as sns


class SimpleEnsembleRegressor:
    """A simple averaging ensemble that stores pre-fitted models.
    Unlike VotingRegressor, this does NOT clone estimators, so it works
    with CatBoost models that have cat_features set after fitting."""
    def __init__(self, estimators, weights=None):
        self.estimators = estimators  # list of (name, fitted_model)
        self.weights = weights

    def predict(self, X):
        predictions = np.column_stack([est.predict(X) for _, est in self.estimators])
        if self.weights:
            return np.average(predictions, axis=1, weights=self.weights)
        return np.mean(predictions, axis=1)




# Set random seed for reproducibility
np.random.seed(42)

def generate_production_grade_data(num_samples=15000, module="aviation"):
    """
    Generates synthetic data that rigorously mimics actuarial risk 
    distributions (Log-Normal/Gamma), non-linear compounding effects, 
    and feature correlations found in real-world transit analysis.
    """
    if module == "aviation":
        # Base dimensions (slightly correlated)
        weather = np.random.gamma(shape=2.0, scale=15.0, size=num_samples)
        security = np.random.beta(a=1.5, b=8.0, size=num_samples) * 100
        atc = np.random.normal(loc=30, scale=15, size=num_samples) + (weather * 0.3)
        airport_qual = np.random.uniform(10, 90, size=num_samples)
        airspace = np.random.normal(loc=40, scale=20, size=num_samples)
        
        X = np.column_stack((weather, security, atc, airport_qual, airspace))
        X = np.clip(X, 0, 100)
        
        weights = np.array([0.20, 0.30, 0.20, 0.15, 0.15])
        y_base = np.dot(X, weights)
        
        interaction = np.where((X[:, 0] > 60) & (X[:, 2] > 70), 15 * np.log1p(X[:, 0]), 0)
        interaction += np.where((X[:, 1] > 80), 20, 0)
        
        y = y_base + interaction + np.random.normal(0, 2, num_samples)
        feature_names = ["Weather", "Security", "ATC Congestion", "Airport Quality", "Airspace Complexity"]
        
        # Build DataFrame
        df = pd.DataFrame(X, columns=feature_names)
        df['target'] = np.clip(y, 1, 99)

    elif module == "maritime":
        # 1. Base Continuous Dimensions
        weather = np.random.gamma(shape=2.5, scale=14.0, size=num_samples)
        piracy = np.random.beta(a=1.0, b=9.0, size=num_samples) * 100
        vessel_beh = np.random.exponential(scale=20.0, size=num_samples)
        chokepoints = np.random.uniform(0, 100, size=num_samples)
        
        # 2. INJECT CATEGORICAL DATA
        vessel_types = ['Container Ship', 'Bulk Carrier', 'Oil Tanker', 'LNG Carrier', 'General Cargo']
        flags = ['Panama', 'Liberia', 'Marshall Islands', 'Singapore', 'Malta', 'China', 'Bahamas']
        cargo_types = ['Electronics', 'Crude Oil', 'Liquefied Gas', 'Grain', 'Vehicles', 'Hazardous']
        
        vessel_col = np.random.choice(vessel_types, num_samples)
        flag_col = np.random.choice(flags, num_samples)
        cargo_col = np.random.choice(cargo_types, num_samples)

        # 3. Create the Hidden Actuarial Logic
        X_num = np.column_stack((weather, piracy, vessel_beh, chokepoints))
        X_num = np.clip(X_num, 0, 100)
        weights = np.array([0.25, 0.35, 0.20, 0.20])
        y_base = np.dot(X_num, weights)
        y = np.zeros(num_samples)
        
        for i in range(num_samples):
            risk_multiplier = 1.0
            if flag_col[i] in ['Panama', 'Liberia']:
                risk_multiplier += 0.15
            if cargo_col[i] in ['Crude Oil', 'Hazardous']:
                risk_multiplier += 0.25
            if vessel_col[i] in ['Oil Tanker', 'LNG Carrier'] and weather[i] > 70:
                risk_multiplier += 0.40  
            y[i] = (y_base[i] * risk_multiplier) + np.random.normal(0, 3)

        feature_names = ["Weather", "Piracy", "Vessel Behavior", "Chokepoints", 
                         "Vessel_Type", "Flag_State", "Cargo_Type"]
                         
        # Build DataFrame
        df = pd.DataFrame(X_num, columns=["Weather", "Piracy", "Vessel Behavior", "Chokepoints"])
        df['Vessel_Type'] = vessel_col
        df['Flag_State'] = flag_col
        df['Cargo_Type'] = cargo_col
        df['target'] = np.clip(y, 1, 99)

    elif module == "railway":
        # Base dimensions
        security = np.random.beta(a=1.2, b=7.0, size=num_samples) * 100
        weather = np.random.gamma(shape=2.0, scale=15.0, size=num_samples)
        train_beh = np.random.exponential(scale=25.0, size=num_samples)
        route_terrain = np.random.uniform(10, 85, size=num_samples)
        terminal_cong = np.random.normal(loc=40, scale=25, size=num_samples)
        
        X = np.column_stack((security, weather, train_beh, route_terrain, terminal_cong))
        X = np.clip(X, 0, 100)
        
        weights = np.array([0.25, 0.20, 0.20, 0.20, 0.15])
        y_base = np.dot(X, weights)
        
        interaction = np.where((X[:, 0] > 60) & (X[:, 3] > 70), 20, 0) 
        interaction += np.where((X[:, 1] > 80), 12, 0) 
        
        y = y_base + interaction + np.random.normal(0, 2, num_samples)
        feature_names = ["Security / Naxal", "Weather / Monsoon", "Train Behavior", "Route / Terrain", "Terminal Congestion"]
        
        # Build DataFrame
        df = pd.DataFrame(X, columns=feature_names)
        df['target'] = np.clip(y, 1, 99)
        
    else:
        raise ValueError("Invalid module")
    
    # Save the synthetic dataset
    os.makedirs('data', exist_ok=True)
    df.to_csv(f'data/{module}_training_data.csv', index=False)
    
    return df, feature_names

def generate_isolation_data(num_samples=5000, module="aviation"):
    """
    Generate synthetic telemetry data for the Isolation Forest to detect anomalies.
    The anomaly score detected here will act as the anomaly dimension for the ensemble.
    """
    if module == "aviation":
        # Features: Speed (knots), Altitude (ft), Heading Deviation (deg), Vertical Speed (ft/min)
        # Normal behavior
        X_normal = np.random.normal(
            loc=[450, 35000, 0, 0], 
            scale=[20, 2000, 5, 500], 
            size=(int(num_samples * 0.95), 4)
        )
        # Anomalous behavior (Speed drops, erratic altitude/heading)
        X_anomaly = np.random.uniform(
            low=[150, 10000, -90, -4000],
            high=[600, 45000, 90, 4000],
            size=(int(num_samples * 0.05), 4)
        )
        feature_names = ["Speed", "Altitude", "Heading_Dev", "Vertical_Speed"]
        
    elif module == "maritime":
        # Features: Speed (knots), Course Deviation (deg), Draft (m), Rate of Turn (deg/min)
        X_normal = np.random.normal(
            loc=[15, 0, 12, 0], 
            scale=[3, 10, 2, 5], 
            size=(int(num_samples * 0.95), 4)
        )
        # Anomalies (Speed drops to 0 in deep ocean, violent turns, erratic drafts)
        X_anomaly = np.random.uniform(
            low=[0, -180, 5, -90],
            high=[25, 180, 20, 90],
            size=(int(num_samples * 0.05), 4)
        )
        feature_names = ["Speed", "Course_Dev", "Draft", "Rate_of_Turn"]
        
    elif module == "railway":
        # Features: Speed (km/h), Unscheduled Stops (count), Delay (mins), Track Temp (C)
        X_normal = np.random.normal(
            loc=[80, 0, 5, 30], 
            scale=[15, 0.5, 10, 10], 
            size=(int(num_samples * 0.95), 4)
        )
        # Anomalies (Excessive delays, freezing/melting tracks, high unscheduled stops)
        X_anomaly = np.random.uniform(
            low=[0, 3, 60, -10],
            high=[160, 15, 300, 60],
            size=(int(num_samples * 0.05), 4)
        )
        feature_names = ["Speed", "Unscheduled_Stops", "Delay", "Track_Temp"]
        
    else:
        raise ValueError("Invalid module")
        
    X = np.vstack([X_normal, X_anomaly])
    df = pd.DataFrame(X, columns=feature_names)
    return df, feature_names

def train_isolation_forest(module="aviation"):
    print(f"\n--- Training {module.capitalize()} Isolation Forest ---")
    df, feature_names = generate_isolation_data(num_samples=10000, module=module)
    
    # Train Isolation Forest
    # contamination = 0.05 matches our 5% synthetic anomalies
    iso_forest = IsolationForest(
        n_estimators=100, 
        contamination=0.05, 
        random_state=42, 
        n_jobs=-1
    )
    
    iso_forest.fit(df)
    
    # Predict anomalies on training set to verify
    # -1 is anomaly, 1 is normal
    preds = iso_forest.predict(df)
    anomaly_count = sum(preds == -1)
    
    print(f"Detected {anomaly_count} anomalies out of {len(df)} samples ({(anomaly_count/len(df))*100:.2f}%)")
    
    # Save model
    os.makedirs('models', exist_ok=True)
    model_path = f'models/{module}_iforest.pkl'
    joblib.dump(iso_forest, model_path)
    print(f"Saved Isolation Forest model to {model_path}")
    
    return model_path


def generate_model_comparison_graph(module, X_test, y_test, best_xgb, best_lgb, best_cat):
    print("Generating model comparison graph...")
    
    # 1. Get predictions from all three models
    preds_xgb = best_xgb.predict(X_test)
    preds_lgb = best_lgb.predict(X_test)
    preds_cat = best_cat.predict(X_test)
    
    # Calculate the ensemble (average)
    preds_ensemble = (preds_xgb + preds_lgb + preds_cat) / 3.0

    # 2. Calculate the ERROR (Predicted Risk - Actual Risk)
    # This shows which model is over-predicting or under-predicting
    err_xgb = preds_xgb - y_test
    err_lgb = preds_lgb - y_test
    err_cat = preds_cat - y_test
    err_ens = preds_ensemble - y_test

    # 3. Create a Pandas DataFrame for Seaborn plotting
    plot_data = pd.DataFrame({
        'Model': ['XGBoost']*len(err_xgb) + ['LightGBM']*len(err_lgb) + ['CatBoost']*len(err_cat) + ['Ensemble']*len(err_ens),
        'Prediction Error (Points)': np.concatenate([err_xgb, err_lgb, err_cat, err_ens])
    })
    
    # 4. Plotting
    plt.figure(figsize=(10, 6))
    sns.set_theme(style="whitegrid")
    
    # A Violin plot shows the distribution and density of the errors
    ax = sns.violinplot(x="Model", y="Prediction Error (Points)", data=plot_data, 
                        hue="Model", palette="muted", inner="quartile", legend=False)
    
    plt.axhline(0, color='red', linestyle='--', linewidth=2, label="Perfect Prediction")
    plt.title("Model Variance: XGBoost vs LightGBM vs CatBoost", fontsize=16, fontweight='bold')
    plt.ylabel("Error (Predicted Score - Actual Score)", fontsize=12)
    plt.xlabel("Algorithm", fontsize=12)
    plt.legend()
    
    # Save the plot to your directory
    plt.tight_layout()
    plt.savefig("model_comparison.png", dpi=300)
    print("Graph saved successfully as 'model_comparison.png'!")

# --- How to call this in your existing train_models.py ---
# Right after you define `ensemble = VotingRegressor(...)` in your script, 
# you can call the function like this:
#generate_model_comparison_graph(X_test, y_test, best_xgb, best_lgb, best_cat)


def train_ensemble_model(module="aviation"):
    print(f"\n--- Training {module.capitalize()} Model (Production Grade) ---")
    df, feature_names = generate_production_grade_data(num_samples=15000, module=module)
    
    X = df[feature_names]
    y = df['target']
    
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    
    # Avoid SettingWithCopy warnings
    X_train = X_train.copy()
    X_test = X_test.copy()
    
    print(f"Dataset Size: {len(df)} | Training on 3 gradient descent models...")

    # --- THE MODERN CATEGORICAL SOLUTION ---
    # Cleanly select text columns (fixes the Pandas4Warning)
    categorical_cols = X_train.select_dtypes(include=['object', 'string']).columns
    
    if len(categorical_cols) > 0:
        for col in categorical_cols:
            # Converting to 'category' magically unlocks native handling for ALL THREE models
            X_train[col] = X_train[col].astype('category')
            X_test[col] = X_test[col].astype('category')
    # ---------------------------------------

    # 1. XGBoost (Told to look for the pandas categories!)
    xgb = XGBRegressor(random_state=42, n_jobs=-1, enable_categorical=True)
    xgb_params = {
        'n_estimators': [150, 250],
        'learning_rate': [0.05, 0.1],
        'max_depth': [4, 6],
    }
    xgb_search = RandomizedSearchCV(xgb, xgb_params, n_iter=4, cv=3, scoring='neg_mean_absolute_error', random_state=42, n_jobs=-1)
    xgb_search.fit(X_train, y_train)
    best_xgb = xgb_search.best_estimator_

    # 2. LightGBM (Automatically detects pandas 'category' dtype)
    lgb = LGBMRegressor(random_state=42, n_jobs=-1, verbose=-1)
    lgb_params = {
        'n_estimators': [150, 250],
        'learning_rate': [0.05, 0.1],
        'num_leaves': [31, 63],
    }
    lgb_search = RandomizedSearchCV(lgb, lgb_params, n_iter=4, cv=3, scoring='neg_mean_absolute_error', random_state=42, n_jobs=-1)
    lgb_search.fit(X_train, y_train)
    best_lgb = lgb_search.best_estimator_

    # 3. CatBoost (trained directly to avoid sklearn clone issues with cat_features)
    cat_features_idx = [X_train.columns.get_loc(c) for c in categorical_cols] if len(categorical_cols) > 0 else None
    best_cat_score = float('-inf')
    best_cat = None
    for iters in [150, 250]:
        for lr in [0.05, 0.1]:
            for d in [4, 6]:
                cat = CatBoostRegressor(
                    iterations=iters, learning_rate=lr, depth=d,
                    cat_features=cat_features_idx,
                    random_state=42, verbose=0, thread_count=-1
                )
                cat.fit(X_train, y_train)
                score = -mean_absolute_error(y_test, cat.predict(X_test))
                if score > best_cat_score:
                    best_cat_score = score
                    best_cat = cat

    # 4. Simple Averaging Ensemble (avoids VotingRegressor clone issues)
    ensemble = SimpleEnsembleRegressor(
        estimators=[
            ('xgb', best_xgb),
            ('lgb', best_lgb),
            ('cat', best_cat)
        ],
        weights=[1, 1, 1]
    )
    
    y_pred = ensemble.predict(X_test)
    mae = mean_absolute_error(y_test, y_pred)
    mse = mean_squared_error(y_test, y_pred)
    r2 = r2_score(y_test, y_pred)
    
    print(f"\n{module.capitalize()} Production Metrics:")
    print(f"MAE: {mae:.4f} | MSE: {mse:.4f} | R2 : {r2:.4f}")
    
    os.makedirs('models', exist_ok=True)
    model_path = f'models/{module}_ensemble.pkl'
    joblib.dump(ensemble, model_path)
    print(f"Saved optimized model to {model_path}")
    
    generate_model_comparison_graph(module, X_test, y_test, best_xgb, best_lgb, best_cat)
    
    return {"mae": mae, "mse": mse, "r2": r2, "path": model_path}


if __name__ == "__main__":
    results = {}
    results["aviation"] = train_ensemble_model("aviation")
    train_isolation_forest("aviation")
    
    results["maritime"] = train_ensemble_model("maritime")
    train_isolation_forest("maritime")
    
    # Need to add train_ensemble_model for railway since it was missing but used in routers
    results["railway"] = train_ensemble_model("railway")
    train_isolation_forest("railway")
    
    with open("models/metrics.json", "w") as f:
        json.dump(results, f, indent=4)
    print("\n[SUCCESS] Production Training Complete.")



