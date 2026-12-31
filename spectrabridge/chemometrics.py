"""Grouped validation; all transforms fitted within training folds."""
import numpy as np
from sklearn.model_selection import GroupKFold,cross_validate
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA,KernelPCA,FactorAnalysis
from sklearn.cluster import KMeans,AgglomerativeClustering
from sklearn.mixture import GaussianMixture
from sklearn.cross_decomposition import PLSRegression
from sklearn.linear_model import LogisticRegression
from sklearn.dummy import DummyClassifier,DummyRegressor
from sklearn.ensemble import RandomForestClassifier,RandomForestRegressor
from sklearn.svm import SVC,SVR

def evaluate(X,y,groups,task="classification"):
    X=np.asarray(X,float);y=np.asarray(y);groups=np.asarray(groups)
    if X.ndim!=2 or len(X)!=len(y) or len(X)!=len(groups) or not np.isfinite(X).all():raise ValueError("Invalid dataset")
    unique=np.unique(groups)
    if len(unique)<3:raise ValueError("Require at least three independently defined sample/batch/instrument groups")
    cv=list(GroupKFold(n_splits=min(5,len(unique))).split(X,y,groups))
    if any(set(groups[a])&set(groups[b]) for a,b in cv):raise AssertionError("Group leakage")
    if task=="classification":
        if any(len(np.unique(y[a]))<2 for a,_ in cv):raise ValueError("Training fold missing classes")
        models={"dummy":DummyClassifier(strategy="most_frequent"),"logistic":LogisticRegression(max_iter=1000),"svm":SVC(),"random_forest":RandomForestClassifier(n_estimators=100,random_state=42,n_jobs=1)}
        scoring={"balanced_accuracy":"balanced_accuracy","f1_macro":"f1_macro"}
    elif task=="regression":
        models={"dummy":DummyRegressor(),"pls":PLSRegression(n_components=min(5,X.shape[1],min(len(a) for a,_ in cv)-1)),"svr":SVR(),"random_forest":RandomForestRegressor(n_estimators=100,random_state=42,n_jobs=1)}
        scoring={"mae":"neg_mean_absolute_error","rmse":"neg_root_mean_squared_error"}
    else:raise ValueError("Unknown task")
    out={}
    for name,model in models.items():
        result=cross_validate(Pipeline([("scale",StandardScaler()),("model",model)]),X,y,cv=cv,scoring=scoring,error_score="raise")
        out[name]={k[5:]:{"mean":float(np.mean(v)*(-1 if task=="regression" else 1)),"folds":(v*(-1 if task=="regression" else 1)).tolist()} for k,v in result.items() if k.startswith("test_")}
    return {"groups":len(unique),"folds":len(cv),"models":out,"grouping_warning":"Groups must encode connected sample/batch/instrument membership; user must validate independence."}
def explore(X,clusters=3):
    X=np.asarray(X,float)
    if X.ndim!=2 or len(X)<max(3,clusters) or X.shape[1]<2 or not np.isfinite(X).all():raise ValueError("Invalid exploration matrix")
    Z=StandardScaler().fit_transform(X)
    p=PCA(n_components=2,random_state=42);scores=p.fit_transform(Z)
    return {"pca":scores.tolist(),"explained_variance":p.explained_variance_ratio_.tolist(),"kmeans":KMeans(n_clusters=clusters,random_state=42,n_init=10).fit_predict(Z).tolist(),"hierarchical":AgglomerativeClustering(n_clusters=clusters).fit_predict(Z).tolist(),"gmm":GaussianMixture(n_components=clusters,random_state=42).fit_predict(scores).tolist()}
