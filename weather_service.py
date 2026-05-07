import os
from datetime import datetime, timedelta
import requests

from database import get_db_connection

def fahrenheit_to_celsius(temp):
    if temp is not None:
        celsius = (temp - 32) * 5 / 9
        return round(celsius, 2)
    return None

def mph_to_kmph(v_mph):
    if v_mph is not None:
        v_kmph = v_mph * 1.60934
        return round(v_kmph, 2)
    return None

def validar_nome_cidade(cidade):
    if not cidade or not isinstance(cidade, str):
        return 'O nome da cidade é obrigatório'
    if len(cidade.strip()) < 2:
        return 'O nome da cidade deve ter pelo menos 2 caracteres'
    return None

def transformar_dados_clima(dados_clima):
    clima_atual = dados_clima.get('currentConditions', {})
    dias = dados_clima.get('days', [])[:7]

    data_atual = datetime.now().strftime('%d/%m/%Y')

    dados_processados = {
        'data': data_atual,
        'hora': clima_atual.get('datetime'),
        'cidades': dados_clima.get('resolvedAddress'),
        'temperatura': fahrenheit_to_celsius(clima_atual.get('temp')),
        'umidade': clima_atual.get('humidity'),
        'vento': mph_to_kmph(clima_atual.get('windspeed')),
        'precipitacao': clima_atual.get('precip'),
        'icon': clima_atual.get('icon'),
        'previsao': []
    }

    for dia in dias:
        dias_processado = {
            'data': datetime.strptime(dia['datetime'], '%Y-%m-%d').strftime('%d/%m/%Y'),
            'temperatura_max': fahrenheit_to_celsius(dia.get('tempmax')),
            'temperatura_min': fahrenheit_to_celsius(dia.get('tempmin')),
            'umidade': dia.get('humidity'),
            'vento': mph_to_kmph(dia.get('windspeed')),
            'precipitacao': dia.get('precip'),
            'icon': dia.get('icon'),
        }

        dados_processados['previsao'].append(dias_processado)

    return dados_processados

def buscar_clima_por_cidade(cidade):
    msg_erro = validar_nome_cidade(cidade)
    if msg_erro:
        return {'error': True, 'message': msg_erro, 'status': 400}

    cidade_formatada = cidade.strip().lower()
    data_atual = datetime.now().strftime('%d/%m/%Y')

    # =========================================================================
    # 1. VERIFICAR SE JÁ EXISTE NO BANCO DE DADOS
    # =========================================================================
    registro = None
    conn = None
    cur = None
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(
            "SELECT * FROM historico_clima WHERE LOWER(cidade) = %s AND data = %s",
            (cidade_formatada, data_atual)
        )
        registro = cur.fetchone()
    except Exception as e:
        print(f"Erro ao consultar o banco: {e}")
    finally:
        if cur: cur.close()
        if conn: conn.close()

    # 2. CASO ENCONTRE O REGISTRO NO BANCO
    if registro:
        print("📦 Dados recuperados do BANCO DE DADOS!")
        dados_do_banco = {
            'cidades': registro[1].title(),
            'data': registro[2],
            'umidade': registro[3],
            'vento': registro[4],
            'precipitacao': registro[5],
            'temperatura': (registro[6] + registro[7]) / 2,
            'previsao': [{'temperatura_min': registro[6], 'temperatura_max': registro[7]}]
        }
        return {'error': False, 'data': dados_do_banco, 'status': 200, 'cache': True}

    # =========================================================================
    # 3. CASO NÃO EXISTA, FAZER A CONSULTA NA API EXTERNA
    # =========================================================================
    print("🌐 Dados não encontrados no banco. Buscando na API...")
    base_url = os.getenv('BASE_URL_VISUAL_CROSSING')
    api_key = os.getenv('VISUAL_CROSSING_API_KEY')

    if not base_url or not api_key:
        return {'error': True, 'message': 'Configurações de API ausentes.', 'status': 500}

    data_inicial = datetime.now().strftime('%Y-%m-%d')
    data_final = (datetime.now() + timedelta(days=6)).strftime('%Y-%m-%d')
    url = f"{base_url}{cidade}/{data_inicial}/{data_final}?key={api_key}&unitGroup=us&include=days,current"

    try:
        response = requests.get(url, timeout=10)
        if response.status_code == 400:
            return {'error': True, 'message': f"Cidade '{cidade}' não encontrada.", 'status': 400}
        response.raise_for_status()

        dados_response = response.json()
        dados_processados = transformar_dados_clima(dados_response)

        # =====================================================================
        # 4. SALVAR OS DADOS NO BANCO
        # =====================================================================
        conn_insert = None
        cur_insert = None
        try:
            conn_insert = get_db_connection()
            cur_insert = conn_insert.cursor()
            cur_insert.execute("""
                INSERT INTO historico_clima 
                (cidade, data, umidade, vento, precipitacao, temp_min, temp_max)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (
                cidade_formatada,
                dados_processados['data'],
                dados_processados['umidade'],
                dados_processados['vento'],
                dados_processados['precipitacao'],
                dados_processados['previsao'][0]['temperatura_min'],
                dados_processados['previsao'][0]['temperatura_max']
            ))
            conn_insert.commit()
            print("💾 Dados salvos no BANCO DE DADOS com sucesso!")
        except Exception as e:
            print(f"Erro ao salvar no banco: {e}")
        finally:
            if cur_insert: cur_insert.close()
            if conn_insert: conn_insert.close()

        return {'error': False, 'data': dados_processados, 'status': 200, 'cache': False}

    except requests.exceptions.Timeout:
        return {'error': True, 'message': 'Tempo de resposta excedido', 'status': 504}
    except requests.exceptions.RequestException as ex:
        return {'error': True, 'message': f'Erro de conexão: {str(ex)}', 'status': 502}
    except Exception as ex:
        return {'error': True, 'message': f'Erro inesperado: {str(ex)}', 'status': 500}