import streamlit as st
import plotly.graph_objects as go
import pandas as pd
from spectrabridge.core import parse,ImportRejected
from spectrabridge.processing import process,describe,similarity
st.set_page_config(page_title="SpectraBridge Lab",layout="wide")
st.title("SpectraBridge · Scientific Analysis Lab")
st.caption("Local single-user workspace. Files stay in your local Python process.")
files=st.file_uploader("Import spectra",accept_multiple_files=True,type=["dx","jdx","csv","tsv","txt","json","xml","xlsx","h5","npy","parquet","arrow","rruff"])
c1,c2,c3=st.columns(3);xu=c1.text_input("X unit (table formats)");yu=c2.text_input("Y unit (table formats)");tech=c3.text_input("Technique (table formats)","Unknown")
valid=[]
for f in files:
    try:
        s=parse(f.getvalue(),f.name,{"x_unit":xu,"y_unit":yu,"technique":tech});valid.append((f.name,s))
    except ImportRejected as e:st.error(f"{f.name}: {e}")
if valid:
    name=st.selectbox("Measurement",[x[0] for x in valid]);s=dict(valid)[name]
    method=st.selectbox("Processing",["raw","savgol","asls","arpls","snv","vector","wavelet","resample"])
    q=s
    try:
        if method!="raw":q=process(s,method)
    except ValueError as e:st.error(str(e))
    fig=go.Figure();fig.add_scatter(x=s.x,y=s.y,name="Raw",mode="lines")
    if q is not s:fig.add_scatter(x=q.x,y=q.y,name=method,mode="lines")
    fig.update_layout(xaxis_title=s.x_unit,yaxis_title=q.y_unit,template="plotly_white")
    st.plotly_chart(fig,use_container_width=True);st.json(describe(q));st.json(q.manifest())
    st.download_button("Export derived CSV",pd.DataFrame({"x":q.x,"y":q.y}).to_csv(index=False),"spectrum.csv","text/csv")
    if len(valid)>1:
        ref=st.selectbox("Reference",[x[0] for x in valid],key="ref");st.json(similarity(s,dict(valid)[ref]))
