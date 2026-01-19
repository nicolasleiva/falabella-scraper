"""
Falabella Scraping Dashboard
Dashboard interactivo para monitoreo y análisis de productos en Falabella
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime
import json
from pathlib import Path
import sys

# Configuración de la página
st.set_page_config(
    page_title="Falabella Scraper Dashboard",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Estilos CSS personalizados
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #00A650;
        margin-bottom: 1rem;
    }
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1.5rem;
        border-radius: 10px;
        color: white;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
    }
    .success-badge {
        background-color: #00A650;
        color: white;
        padding: 0.25rem 0.75rem;
        border-radius: 15px;
        font-size: 0.85rem;
    }
    .promoted-badge {
        background-color: #FF6B6B;
        color: white;
        padding: 0.25rem 0.75rem;
        border-radius: 15px;
        font-size: 0.85rem;
    }
</style>
""", unsafe_allow_html=True)

# Directorios
RESULTS_DIR = Path("./scraping_results")
RESULTS_DIR.mkdir(exist_ok=True)


def run_scraping(queries, max_pages=3):
    """Ejecuta el scraping de Scrapy"""
    try:
        from scrapy.crawler import CrawlerProcess
        from falabella_spider import FalabellaSpider
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = RESULTS_DIR / f"falabella_{timestamp}.jsonl"
        
        # Configurar el proceso de Scrapy
        process = CrawlerProcess({
            'USER_AGENT': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'ROBOTSTXT_OBEY': False,
            'CONCURRENT_REQUESTS': 4,
            'DOWNLOAD_DELAY': 2,
            'COOKIES_ENABLED': True,
            'AUTOTHROTTLE_ENABLED': True,
            'LOG_LEVEL': 'ERROR',
            'FEEDS': {
                str(output_file): {
                    'format': 'jsonlines',
                    'overwrite': True,
                }
            }
        })
        
        # Ejecutar el spider
        process.crawl(
            FalabellaSpider,
            queries=",".join(queries),
            max_pages=max_pages
        )
        process.start()
        
        # Verificar si se creó el archivo
        if output_file.exists() and output_file.stat().st_size > 0:
            return True, str(output_file), None
        else:
            return False, None, "No se obtuvieron resultados"
    
    except Exception as e:
        return False, None, str(e)


def load_scraping_results(filename=None):
    """Carga los resultados del scraping"""
    if filename:
        result_file = Path(filename)
    else:
        files = sorted(RESULTS_DIR.glob("*.jsonl"), key=lambda x: x.stat().st_mtime, reverse=True)
        if not files:
            return None
        result_file = files[0]
    
    if not result_file.exists():
        return None
    
    products = []
    with open(result_file, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                products.append(json.loads(line))
            except:
                continue
    
    return pd.DataFrame(products) if products else None


def get_available_files():
    """Lista archivos de scraping disponibles"""
    files = sorted(RESULTS_DIR.glob("*.jsonl"), key=lambda x: x.stat().st_mtime, reverse=True)
    return [f.name for f in files]


# Sidebar - Configuración
st.sidebar.markdown("### 🎯 Configuración de Scraping")

# Gestión de queries
if 'queries' not in st.session_state:
    st.session_state.queries = ['bloqueador transparente', 'protector solar facial']

st.sidebar.markdown("**Queries de búsqueda:**")
new_query = st.sidebar.text_input("Agregar nueva query:")
if st.sidebar.button("➕ Agregar") and new_query:
    if new_query not in st.session_state.queries:
        st.session_state.queries.append(new_query)
        st.rerun()

# Mostrar queries actuales
for idx, query in enumerate(st.session_state.queries):
    col1, col2 = st.sidebar.columns([4, 1])
    col1.text(f"• {query}")
    if col2.button("❌", key=f"del_{idx}"):
        st.session_state.queries.pop(idx)
        st.rerun()

max_pages = st.sidebar.slider("Páginas por query:", 1, 10, 3)

# Botón para ejecutar scraping
st.sidebar.markdown("---")
if st.sidebar.button("🚀 Iniciar", type="primary", width='stretch'):
    if not st.session_state.queries:
        st.sidebar.error("Agrega al menos una query")
    else:
        with st.spinner("Ejecutando scraping... Esto puede tomar varios minutos."):
            success, output_file, error = run_scraping(st.session_state.queries, max_pages)
            
            if success:
                st.sidebar.success(f"✅ Scraping completado!")
                st.session_state.last_scraping = output_file
                st.rerun()
            else:
                st.sidebar.error(f"❌ Error: {error}")

# Selector de archivo de resultados
st.sidebar.markdown("---")
st.sidebar.markdown("### 📁 Resultados")
available_files = get_available_files()
if available_files:
    selected_file = st.sidebar.selectbox(
        "Seleccionar archivo:",
        available_files,
        index=0
    )
    selected_path = str(RESULTS_DIR / selected_file)
else:
    selected_file = None
    selected_path = None
    st.sidebar.info("No hay resultados disponibles. Ejecuta un scraping primero.")

# Header principal
st.markdown('<p class="main-header">🔍 Falabella Product Scraper</p>', unsafe_allow_html=True)
st.markdown("Dashboard de análisis competitivo y posicionamiento de productos")

# Cargar datos
if selected_path is None:
    st.warning("⚠️ No hay resultados disponibles")
    st.info("Por favor, configura las queries en la barra lateral y haz clic en 'Iniciar' para empezar.")
elif selected_path:
    df = load_scraping_results(selected_path)
    
    if df is not None and not df.empty:
        # Tabs principales
        tab1, tab2, tab3, tab4 = st.tabs([
            "📊 Overview", 
            "🎯 Análisis por Query", 
            "📦 Productos",
            "📈 Insights"
        ])
        
        # TAB 1: OVERVIEW
        with tab1:
            # Métricas principales
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                st.metric(
                    label="Total Productos",
                    value=len(df),
                    delta=f"{len(df['query'].unique())} queries"
                )
            
            with col2:
                promoted_count = df['is_promoted'].sum()
                promoted_pct = (promoted_count / len(df) * 100) if len(df) > 0 else 0
                st.metric(
                    label="Productos Promocionados",
                    value=promoted_count,
                    delta=f"{promoted_pct:.1f}%"
                )
            
            with col3:
                avg_price = df['price_current'].dropna().mean()
                st.metric(
                    label="Precio Promedio",
                    value=f"${avg_price:,.0f}"
                )
            
            with col4:
                if 'rating' in df.columns and len(df['rating'].dropna()) > 0:
                    avg_rating = df['rating'].dropna().mean()
                    st.metric(
                        label="Rating Promedio",
                        value=f"{avg_rating:.1f} ⭐"
                    )
                else:
                    st.metric(
                        label="Rating Promedio",
                        value="N/A"
                    )
            
            st.markdown("---")
            
            # Gráficos principales
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown("#### 🏷️ Distribución de Marcas (Top 10)")
                if 'brand' in df.columns:
                    brand_counts = df['brand'].value_counts().head(10)
                    fig = px.bar(
                        x=brand_counts.index,
                        y=brand_counts.values,
                        labels={'x': 'Marca', 'y': 'Cantidad'},
                        color=brand_counts.values,
                        color_continuous_scale='Viridis'
                    )
                    fig.update_layout(showlegend=False, height=350)
                    st.plotly_chart(fig, width='stretch')
                else:
                    st.info("No hay datos de marcas disponibles")
            
            with col2:
                st.markdown("#### 💰 Distribución de Precios")
                if 'price_current' in df.columns and len(df[df['price_current'].notna()]) > 0:
                    fig = px.histogram(
                        df[df['price_current'].notna()],
                        x='price_current',
                        nbins=20,
                        labels={'price_current': 'Precio (CLP)'},
                        color_discrete_sequence=['#00A650']
                    )
                    fig.update_layout(height=350, showlegend=False)
                    st.plotly_chart(fig, width='stretch')
                else:
                    st.info("No hay datos de precios disponibles")
            
            # Productos promocionados vs no promocionados
            st.markdown("#### 🎯 Análisis de Promociones")
            col1, col2 = st.columns(2)
            
            with col1:
                if 'is_promoted' in df.columns:
                    promo_data = df['is_promoted'].value_counts()
                    
                    # Asegurar que hay datos para ambas categorías
                    if len(promo_data) == 1:
                        # Convertir a diccionario, agregar la categoría faltante, y volver a convertir
                        promo_dict = promo_data.to_dict()
                        if True not in promo_dict:
                            promo_dict[True] = 0
                        else:
                            promo_dict[False] = 0
                        promo_data = pd.Series(promo_dict).sort_index(ascending=False)
                    
                    # Crear nombres basados en los valores reales
                    names = []
                    values = []
                    for is_prom in sorted(promo_data.index, reverse=True):
                        names.append('Promocionado' if is_prom else 'Regular')
                        values.append(promo_data[is_prom])
                    
                    fig = px.pie(
                        values=values,
                        names=names,
                        color_discrete_sequence=['#FF6B6B', '#4ECDC4']
                    )
                    fig.update_traces(textposition='inside', textinfo='percent+label')
                    fig.update_layout(height=300)
                    st.plotly_chart(fig, width='stretch')
                else:
                    st.info("No hay datos de promociones")
            
            with col2:
                # Comparación de precios promocionados vs regulares
                if 'is_promoted' in df.columns and 'price_current' in df.columns:
                    promo_comparison = df.groupby('is_promoted')['price_current'].mean().reset_index()
                    
                    # Asegurar que hay ambas categorías
                    if len(promo_comparison) == 1:
                        if True not in promo_comparison['is_promoted'].values:
                            promo_comparison = pd.concat([promo_comparison, pd.DataFrame({'is_promoted': [True], 'price_current': [0]})])
                        else:
                            promo_comparison = pd.concat([promo_comparison, pd.DataFrame({'is_promoted': [False], 'price_current': [0]})])
                    
                    promo_comparison['is_promoted'] = promo_comparison['is_promoted'].map({True: 'Promocionado', False: 'Regular'})
                    
                    fig = px.bar(
                        promo_comparison,
                        x='is_promoted',
                        y='price_current',
                        labels={'price_current': 'Precio Promedio', 'is_promoted': 'Tipo'},
                        color='is_promoted',
                        color_discrete_map={'Promocionado': '#FF6B6B', 'Regular': '#4ECDC4'}
                    )
                    fig.update_layout(height=300, showlegend=False)
                    st.plotly_chart(fig, width='stretch')
                else:
                    st.info("No hay datos suficientes para comparación")
        
        # TAB 2: ANÁLISIS POR QUERY
        with tab2:
            st.markdown("### 🎯 Análisis Detallado por Query")
            
            selected_query = st.selectbox(
                "Seleccionar query:",
                df['query'].unique()
            )
            
            query_df = df[df['query'] == selected_query].copy()
            
            if not query_df.empty:
                # Métricas de la query
                col1, col2, col3, col4 = st.columns(4)
                
                with col1:
                    st.metric("Productos", len(query_df))
                
                with col2:
                    promoted = query_df['is_promoted'].sum()
                    st.metric("Promocionados", promoted)
                
                with col3:
                    avg_pos = query_df['position'].mean()
                    st.metric("Posición Promedio", f"{avg_pos:.1f}")
                
                with col4:
                    avg_price_query = query_df['price_current'].dropna().mean()
                    st.metric("Precio Promedio", f"${avg_price_query:,.0f}")
                
                st.markdown("---")
                
                # Top 10 productos de la query
                st.markdown("#### 🏆 Top 10 Productos")
                
                top_10 = query_df.sort_values('position').head(10)
                
                for idx, row in top_10.iterrows():
                    with st.container():
                        col1, col2, col3, col4 = st.columns([1, 3, 2, 2])
                        
                        with col1:
                            st.markdown(f"**#{int(row['position'])}**")
                        
                        with col2:
                            brand_name = row['brand'] if pd.notna(row['brand']) else 'N/A'
                            product_name = row['name'] if pd.notna(row['name']) else 'N/A'
                            st.markdown(f"**{brand_name}**")
                            st.caption(product_name)
                        
                        with col3:
                            price = row['price_current'] if pd.notna(row['price_current']) else 0
                            st.markdown(f"💵 ${price:,.0f}")
                            
                            if row['is_promoted']:
                                st.markdown('<span class="promoted-badge">PROMOCIONADO</span>', unsafe_allow_html=True)
                        
                        with col4:
                            if pd.notna(row['product_code']):
                                st.code(f"SKU: {row['product_code']}", language=None)
                            
                            if pd.notna(row['rating']):
                                st.caption(f"⭐ {row['rating']:.1f} ({int(row['reviews_count']) if pd.notna(row['reviews_count']) else 0} reseñas)")
                        
                        st.markdown("---")
                
                # Gráfico de posiciones
                col1, col2 = st.columns(2)
                
                with col1:
                    st.markdown("#### 📍 Distribución de Posiciones")
                    # Limpiar datos para el gráfico
                    plot_df = query_df.copy()
                    plot_df['reviews_count'] = plot_df['reviews_count'].fillna(1)
                    plot_df = plot_df[plot_df['price_current'].notna()]
                    
                    if not plot_df.empty:
                        fig = px.scatter(
                            plot_df,
                            x='position',
                            y='price_current',
                            color='is_promoted',
                            size='reviews_count',
                            hover_data=['brand', 'name'],
                            color_discrete_map={True: '#FF6B6B', False: '#4ECDC4'},
                            labels={'position': 'Posición', 'price_current': 'Precio'}
                        )
                        st.plotly_chart(fig, width='stretch')
                    else:
                        st.info("No hay datos de precio disponibles")
                
                with col2:
                    st.markdown("#### 🏷️ Marcas en esta Query")
                    brand_dist = query_df['brand'].dropna().value_counts().head(10)
                    
                    if len(brand_dist) > 0:
                        fig = px.bar(
                            x=brand_dist.values,
                            y=brand_dist.index,
                            orientation='h',
                            labels={'x': 'Cantidad', 'y': 'Marca'},
                            color=brand_dist.values,
                            color_continuous_scale='Blues'
                        )
                        fig.update_layout(showlegend=False)
                        st.plotly_chart(fig, width='stretch')
                    else:
                        st.info("No hay datos de marcas para esta query")
        
        # TAB 3: PRODUCTOS
        with tab3:
            st.markdown("### 📦 Búsqueda de Productos")
            
            # Filtros
            col1, col2, col3 = st.columns(3)
            
            with col1:
                search_query = st.selectbox("Query:", ['Todas'] + list(df['query'].unique()))
            
            with col2:
                unique_brands = ['Todas'] + list(df['brand'].dropna().unique())
                search_brand = st.selectbox("Marca:", unique_brands if len(unique_brands) > 1 else ['Todas'])
            
            with col3:
                promoted_filter = st.selectbox("Estado:", ['Todos', 'Promocionados', 'Regulares'])
            
            # Buscar por código de producto
            product_code_search = st.text_input("🔍 Buscar por código de producto (SKU):")
            
            # Aplicar filtros
            filtered_df = df.copy()
            
            if search_query != 'Todas':
                filtered_df = filtered_df[filtered_df['query'] == search_query]
            
            if search_brand != 'Todas':
                filtered_df = filtered_df[filtered_df['brand'] == search_brand]
            
            if promoted_filter == 'Promocionados':
                filtered_df = filtered_df[filtered_df['is_promoted'] == True]
            elif promoted_filter == 'Regulares':
                filtered_df = filtered_df[filtered_df['is_promoted'] == False]
            
            if product_code_search:
                filtered_df = filtered_df[
                    filtered_df['product_code'].astype(str).str.contains(product_code_search, na=False)
                ]
            
            st.markdown(f"**{len(filtered_df)} productos encontrados**")
            
            # Mostrar resultados
            if not filtered_df.empty:
                display_df = filtered_df[[
                    'position', 'query', 'brand', 'name', 'price_current', 
                    'product_code', 'is_promoted', 'rating', 'reviews_count'
                ]].copy()
                
                display_df = display_df.rename(columns={
                    'position': 'Posición',
                    'query': 'Query',
                    'brand': 'Marca',
                    'name': 'Producto',
                    'price_current': 'Precio',
                    'product_code': 'SKU',
                    'is_promoted': 'Promocionado',
                    'rating': 'Rating',
                    'reviews_count': 'Reseñas'
                })
                
                st.dataframe(
                    display_df,
                    width='stretch',
                    hide_index=True,
                    column_config={
                        "Precio": st.column_config.NumberColumn(
                            format="$%d"
                        ),
                        "Rating": st.column_config.NumberColumn(
                            format="%.1f ⭐"
                        ),
                        "Promocionado": st.column_config.CheckboxColumn()
                    }
                )
                
                # Exportar resultados
                csv = display_df.to_csv(index=False).encode('utf-8')
                st.download_button(
                    label="📥 Descargar resultados (CSV)",
                    data=csv,
                    file_name=f"falabella_filtered_{datetime.now().strftime('%Y%m%d')}.csv",
                    mime="text/csv",
                )
        
        # TAB 4: INSIGHTS
        with tab4:
            st.markdown("### 📈 Insights y Recomendaciones")
            
            # Análisis de competencia por marca
            st.markdown("#### 🏆 Análisis Competitivo por Marca")
            
            # Filtrar datos válidos (sin marcas NaN)
            df_valid_brand = df[df['brand'].notna()].copy()
            
            if not df_valid_brand.empty:
                brand_analysis = df_valid_brand.groupby('brand').agg({
                    'product_code': 'count',
                    'position': 'mean',
                    'price_current': 'mean',
                    'is_promoted': 'sum',
                    'rating': 'mean',
                    'reviews_count': 'sum'
                }).reset_index()
                
                brand_analysis.columns = [
                    'Marca', 'Total Productos', 'Posición Promedio', 
                    'Precio Promedio', 'Productos Promocionados', 'Rating Promedio', 'Total Reseñas'
                ]
                
                # Convertir columnas a tipos numéricos adecuados
                brand_analysis['Posición Promedio'] = pd.to_numeric(brand_analysis['Posición Promedio'], errors='coerce')
                brand_analysis['Precio Promedio'] = pd.to_numeric(brand_analysis['Precio Promedio'], errors='coerce')
                brand_analysis['Rating Promedio'] = pd.to_numeric(brand_analysis['Rating Promedio'], errors='coerce')
                brand_analysis['Productos Promocionados'] = pd.to_numeric(brand_analysis['Productos Promocionados'], errors='coerce')
                brand_analysis['Total Reseñas'] = pd.to_numeric(brand_analysis['Total Reseñas'], errors='coerce')
                
                # Reemplazar NaN con 0 para las columnas que lo necesitan
                brand_analysis['Rating Promedio'] = brand_analysis['Rating Promedio'].fillna(0)
                brand_analysis['Productos Promocionados'] = brand_analysis['Productos Promocionados'].fillna(0)
                brand_analysis['Total Reseñas'] = brand_analysis['Total Reseñas'].fillna(0)
                
                brand_analysis = brand_analysis.sort_values('Total Productos', ascending=False).head(15)
                
                st.dataframe(
                    brand_analysis,
                    width='stretch',
                    hide_index=True,
                    column_config={
                        "Precio Promedio": st.column_config.NumberColumn(format="$%.0f"),
                        "Posición Promedio": st.column_config.NumberColumn(format="%.1f"),
                        "Rating Promedio": st.column_config.NumberColumn(format="%.1f ⭐")
                    }
                )
                
                # Insights automáticos
                st.markdown("#### 💡 Insights Clave")
                
                col1, col2 = st.columns(2)
                
                with col1:
                    st.markdown("**🎯 Posicionamiento:**")
                    top_brand_position = brand_analysis.nsmallest(1, 'Posición Promedio')
                    if not top_brand_position.empty:
                        st.success(f"✨ **{top_brand_position.iloc[0]['Marca']}** tiene la mejor posición promedio ({top_brand_position.iloc[0]['Posición Promedio']:.1f})")
                    
                    top_brand_promo = brand_analysis.nlargest(1, 'Productos Promocionados')
                    if not top_brand_promo.empty:
                        st.info(f"📢 **{top_brand_promo.iloc[0]['Marca']}** tiene más productos promocionados ({int(top_brand_promo.iloc[0]['Productos Promocionados'])})")
                
                with col2:
                    st.markdown("**💰 Pricing:**")
                    most_expensive = brand_analysis.nlargest(1, 'Precio Promedio')
                    if not most_expensive.empty:
                        st.warning(f"💎 **{most_expensive.iloc[0]['Marca']}** es la marca más cara (${most_expensive.iloc[0]['Precio Promedio']:,.0f} promedio)")
                    
                    best_value = brand_analysis.nlargest(1, 'Rating Promedio')
                    if not best_value.empty:
                        st.success(f"⭐ **{best_value.iloc[0]['Marca']}** tiene el mejor rating ({best_value.iloc[0]['Rating Promedio']:.1f})")
                
                # Gráfico de correlación precio vs posición
                st.markdown("#### 📊 Relación Precio vs Posición")
                
                scatter_df = df[df['price_current'].notna()].copy()
                scatter_df['brand'] = scatter_df['brand'].fillna('Sin marca')
                
                if not scatter_df.empty:
                    fig = px.scatter(
                        scatter_df,
                        x='price_current',
                        y='position',
                        color='brand',
                        size='reviews_count',
                        hover_data=['name', 'query'],
                        labels={'price_current': 'Precio (CLP)', 'position': 'Posición en Resultados'},
                        title='¿Los productos más caros aparecen primero?'
                    )
                    fig.update_yaxes(autorange='reversed')  # Invertir eje Y para que posición 1 esté arriba
                    st.plotly_chart(fig, width='stretch')
                else:
                    st.info("No hay datos de precios para mostrar")
            else:
                st.info("No hay datos de marcas disponibles para el análisis")
    
    else:
        st.warning("⚠️ No se pudieron cargar los datos del archivo seleccionado")

else:
    st.info("👈 Configura las queries y ejecuta un scraping para comenzar")

# Footer
st.markdown("---")
st.markdown(
    """
    <div style='text-align: center; color: #666;'>
        <p>Falabella Product Scraper Dashboard | Powered by Nico Leiva</p>
    </div>
    """,
    unsafe_allow_html=True
)