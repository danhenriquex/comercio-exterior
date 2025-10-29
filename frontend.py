import io
import json
from datetime import date, datetime

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st
import urllib3

# Configuração da página
st.set_page_config(
    page_title="ComexStat API Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Desabilitar warnings SSL
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


# Classe da API (versão simplificada para Streamlit)
class ComexStatAPI:
    def __init__(self):
        self.base_url = "https://api-comexstat.mdic.gov.br/general"
        self.headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36",
        }

    def consultar_dados(self, payload, language="pt"):
        try:
            response = requests.post(
                self.base_url,
                json=payload,
                headers=self.headers,
                params={"language": language},
                timeout=30,
                verify=False,
            )

            if response.status_code == 200:
                return response.json(), None
            else:
                return None, f"Erro {response.status_code}: {response.text}"

        except Exception as e:
            return None, f"Erro na requisição: {str(e)}"

    def processar_dados(self, dados):
        if not dados or "data" not in dados or "list" not in dados["data"]:
            return None

        df = pd.DataFrame(dados["data"]["list"])

        # Processar colunas de tempo
        if "year" in df.columns and "monthNumber" in df.columns:
            df["year"] = df["year"].astype(str)
            df["monthNumber"] = df["monthNumber"].astype(str).str.zfill(2)
            df["ano_mes"] = df["year"] + "-" + df["monthNumber"]

            meses = {
                "01": "Janeiro",
                "02": "Fevereiro",
                "03": "Março",
                "04": "Abril",
                "05": "Maio",
                "06": "Junho",
                "07": "Julho",
                "08": "Agosto",
                "09": "Setembro",
                "10": "Outubro",
                "11": "Novembro",
                "12": "Dezembro",
            }
            df["mes_nome"] = df["monthNumber"].map(meses)

        # Converter métricas para numérico
        colunas_numericas = [
            "metricFOB",
            "metricCIF",
            "metricKG",
            "metricStatistic",
            "metricFreight",
            "metricInsurance",
        ]
        for col in colunas_numericas:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

        return df


# Dicionários de códigos (exemplos principais)
PAISES_PRINCIPAIS = {
    "Todos": None,
    "Argentina": 160,
    "China": 158,
    "Estados Unidos": 249,
    "Alemanha": 230,
    "Chile": 155,
    "Uruguai": 77,
    "Paraguai": 45,
    "França": 187,
    "Itália": 199,
    "Japão": 37,
}

ESTADOS_BRASIL = {
    "Todos": None,
    "São Paulo": 26,
    "Rio de Janeiro": 19,
    "Minas Gerais": 13,
    "Rio Grande do Sul": 23,
    "Paraná": 18,
    "Santa Catarina": 24,
    "Bahia": 5,
    "Espírito Santo": 8,
    "Ceará": 6,
    "Pernambuco": 17,
}

# Cache para manter os dados
if "dados_api" not in st.session_state:
    st.session_state.dados_api = None
if "df_processado" not in st.session_state:
    st.session_state.df_processado = None

# Interface Principal
st.title("📊 ComexStat API Dashboard")
st.markdown("**Interface para consulta de dados de comércio exterior do Brasil**")

# Sidebar - Configurações da Requisição
st.sidebar.header("⚙️ Configurações da Consulta")

# Fluxo (Import/Export)
flow = st.sidebar.selectbox(
    "Tipo de Fluxo:",
    ["export", "import"],
    format_func=lambda x: "Exportação" if x == "export" else "Importação",
)

# Período
st.sidebar.subheader("📅 Período")
col1, col2 = st.sidebar.columns(2)

with col1:
    ano_inicio = st.selectbox(
        "Ano Inicial:", range(1997, datetime.now().year + 1), index=26
    )  # 2023
    mes_inicio = st.selectbox(
        "Mês Inicial:", range(1, 13), format_func=lambda x: f"{x:02d}"
    )

with col2:
    ano_fim = st.selectbox(
        "Ano Final:", range(1997, datetime.now().year + 1), index=26
    )  # 2023
    mes_fim = st.selectbox(
        "Mês Final:", range(1, 13), index=11, format_func=lambda x: f"{x:02d}"
    )

period_from = f"{ano_inicio}-{mes_inicio:02d}"
period_to = f"{ano_fim}-{mes_fim:02d}"

# Filtros
st.sidebar.subheader("🔍 Filtros")

# Filtro de países
use_country_filter = st.sidebar.checkbox("Filtrar por países específicos")
selected_countries = []
if use_country_filter:
    paises_selecionados = st.sidebar.multiselect(
        "Selecione os países:",
        list(PAISES_PRINCIPAIS.keys())[1:],  # Excluir "Todos"
    )
    selected_countries = [
        PAISES_PRINCIPAIS[p]
        for p in paises_selecionados
        if PAISES_PRINCIPAIS[p] is not None
    ]

# Filtro de estados
use_state_filter = st.sidebar.checkbox("Filtrar por estados específicos")
selected_states = []
if use_state_filter:
    estados_selecionados = st.sidebar.multiselect(
        "Selecione os estados:",
        list(ESTADOS_BRASIL.keys())[1:],  # Excluir "Todos"
    )
    selected_states = [
        ESTADOS_BRASIL[e] for e in estados_selecionados if ESTADOS_BRASIL[e] is not None
    ]

# Detalhes
st.sidebar.subheader("📋 Detalhes")
details = st.sidebar.multiselect(
    "Selecione os detalhes:",
    ["country", "state", "ncm", "section", "chapter"],
    default=["country", "state"],
)

# Métricas
st.sidebar.subheader("📊 Métricas")
metrics = st.sidebar.multiselect(
    "Selecione as métricas:",
    [
        "metricFOB",
        "metricCIF",
        "metricKG",
        "metricStatistic",
        "metricFreight",
        "metricInsurance",
    ],
    default=["metricFOB", "metricKG"],
)

# Idioma
language = st.sidebar.selectbox(
    "Idioma:",
    ["pt", "en", "es"],
    format_func=lambda x: {"pt": "Português", "en": "English", "es": "Español"}[x],
)

# Construir payload
filters = []
if selected_countries:
    filters.append({"filter": "country", "values": selected_countries})
if selected_states:
    filters.append({"filter": "state", "values": selected_states})

payload = {
    "flow": flow,
    "monthDetail": True,
    "period": {"from": period_from, "to": period_to},
    "filters": filters,
    "details": details,
    "metrics": metrics,
}

# Área principal
col1, col2 = st.columns([2, 1])

with col1:
    st.subheader("🔧 Payload da Requisição")
    st.json(payload)

with col2:
    st.subheader("🚀 Executar Consulta")

    if st.button("📥 Consultar API", type="primary", use_container_width=True):
        if not details or not metrics:
            st.error("❌ Selecione pelo menos um detalhe e uma métrica!")
        else:
            with st.spinner("🔄 Consultando API ComexStat..."):
                api = ComexStatAPI()
                dados, erro = api.consultar_dados(payload, language)

                if erro:
                    st.error(f"❌ {erro}")
                elif dados:
                    st.session_state.dados_api = dados
                    st.session_state.df_processado = api.processar_dados(dados)
                    st.success("✅ Dados obtidos com sucesso!")
                    st.rerun()

# Exibir resultados se houver dados
if st.session_state.dados_api and st.session_state.df_processado is not None:
    df = st.session_state.df_processado

    st.header("📊 Resultados")

    # Métricas gerais
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Total de Registros", len(df))

    with col2:
        if "metricFOB" in df.columns:
            total_fob = df["metricFOB"].sum()
            st.metric("Total FOB (US$)", f"{total_fob:,.0f}")

    with col3:
        if "metricKG" in df.columns:
            total_kg = df["metricKG"].sum()
            st.metric("Total Peso (KG)", f"{total_kg:,.0f}")

    with col4:
        if "ano_mes" in df.columns:
            meses_unicos = df["ano_mes"].nunique()
            st.metric("Períodos", meses_unicos)

    # Tabs para diferentes visualizações
    tab1, tab2, tab3, tab4 = st.tabs(
        ["📋 Dados", "📈 Gráficos", "🌍 Por País", "📁 Download"]
    )

    with tab1:
        st.subheader("📋 Tabela de Dados")

        # Filtros na tabela
        col1, col2 = st.columns(2)
        with col1:
            if "country" in df.columns:
                paises_filtro = st.multiselect(
                    "Filtrar países na tabela:",
                    df["country"].unique() if "country" in df.columns else [],
                )
                if paises_filtro:
                    df = df[df["country"].isin(paises_filtro)]

        with col2:
            if "ano_mes" in df.columns:
                meses_filtro = st.multiselect(
                    "Filtrar meses na tabela:",
                    sorted(df["ano_mes"].unique()) if "ano_mes" in df.columns else [],
                )
                if meses_filtro:
                    df = df[df["ano_mes"].isin(meses_filtro)]

        st.dataframe(df, use_container_width=True)

    with tab2:
        st.subheader("📈 Visualizações")

        if "ano_mes" in df.columns and "metricFOB" in df.columns:
            # Gráfico temporal
            df_temporal = df.groupby("ano_mes")["metricFOB"].sum().reset_index()
            fig_temporal = px.line(
                df_temporal,
                x="ano_mes",
                y="metricFOB",
                title=f"Evolução Temporal - {flow.title()}",
                labels={"metricFOB": "Valor FOB (US$)", "ano_mes": "Período"},
            )
            st.plotly_chart(fig_temporal, use_container_width=True)

        if "country" in df.columns and "metricFOB" in df.columns:
            # Top países
            df_paises = (
                df.groupby("country")["metricFOB"]
                .sum()
                .reset_index()
                .sort_values("metricFOB", ascending=False)
                .head(10)
            )
            fig_paises = px.bar(
                df_paises,
                x="metricFOB",
                y="country",
                orientation="h",
                title="Top 10 Países por Valor FOB",
                labels={"metricFOB": "Valor FOB (US$)", "country": "País"},
            )
            st.plotly_chart(fig_paises, use_container_width=True)

    with tab3:
        st.subheader("🌍 Análise por País")

        if "country" in df.columns:
            pais_selecionado = st.selectbox(
                "Selecione um país para análise detalhada:", df["country"].unique()
            )

            if pais_selecionado:
                df_pais = df[df["country"] == pais_selecionado]

                col1, col2 = st.columns(2)

                with col1:
                    st.metric(
                        f"Total FOB - {pais_selecionado}",
                        (
                            f"US$ {df_pais['metricFOB'].sum():,.0f}"
                            if "metricFOB" in df_pais.columns
                            else "N/A"
                        ),
                    )

                with col2:
                    st.metric(
                        f"Total Peso - {pais_selecionado}",
                        (
                            f"{df_pais['metricKG'].sum():,.0f} KG"
                            if "metricKG" in df_pais.columns
                            else "N/A"
                        ),
                    )

                if "ano_mes" in df_pais.columns and "metricFOB" in df_pais.columns:
                    df_pais_temporal = (
                        df_pais.groupby("ano_mes")["metricFOB"].sum().reset_index()
                    )
                    fig_pais = px.line(
                        df_pais_temporal,
                        x="ano_mes",
                        y="metricFOB",
                        title=f"Evolução Temporal - {pais_selecionado}",
                        labels={"metricFOB": "Valor FOB (US$)", "ano_mes": "Período"},
                    )
                    st.plotly_chart(fig_pais, use_container_width=True)

                st.dataframe(df_pais, use_container_width=True)

    with tab4:
        st.subheader("� Download dos Dados")

        col1, col2 = st.columns(2)

        with col1:
            # Download CSV
            csv_buffer = io.StringIO()
            df.to_csv(csv_buffer, index=False, encoding="utf-8")
            csv_data = csv_buffer.getvalue()

            st.download_button(
                label="📄 Download CSV",
                data=csv_data,
                file_name=f"comexstat_{flow}_{period_from}_{period_to}.csv",
                mime="text/csv",
                use_container_width=True,
            )

        with col2:
            # Download JSON
            json_data = json.dumps(
                st.session_state.dados_api, indent=2, ensure_ascii=False
            )

            st.download_button(
                label="📋 Download JSON",
                data=json_data,
                file_name=f"comexstat_{flow}_{period_from}_{period_to}.json",
                mime="application/json",
                use_container_width=True,
            )

        # Informações sobre os dados
        st.info(
            f"""
        **Informações dos dados baixados:**
        - Período: {period_from} até {period_to}
        - Fluxo: {flow.title()}
        - Registros: {len(df)}
        - Detalhes: {', '.join(details)}
        - Métricas: {', '.join(metrics)}
        """
        )

# Footer
st.markdown("---")
st.markdown(
    """
    <div style='text-align: center'>
        <p>🚀 <strong>ComexStat API Dashboard</strong> | 
        Desenvolvido para consultas de comércio exterior brasileiro<br>
        📡 API: <a href='https://api-comexstat.mdic.gov.br' target='_blank'>ComexStat MDIC</a></p>
    </div>
    """,
    unsafe_allow_html=True,
)
