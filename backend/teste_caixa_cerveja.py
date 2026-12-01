"""
Verificação: produto "Caixa de Cerveja 12 un" criado pela migração (uma vez só),
no grupo de promoções, com cupom de R$ 60,00 por caixa e limite de 1 caixa.

Rodar: python teste_caixa_cerveja.py
"""
import importlib.util, os, sys, tempfile

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
_tmp = tempfile.NamedTemporaryFile(suffix='.db', delete=False)
_tmp.close()
os.environ['DATABASE_PATH'] = _tmp.name
os.environ.pop('DATABASE_URL', None)

_spec = importlib.util.spec_from_file_location('appv2', os.path.join(BASE, 'app-v2.py'))
appv2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(appv2)
import database

client = appv2.app.test_client()
_FOTO = 'data:image/png;base64,' + ('A' * 2500)


def produtos():
    conn = database.get_db(); c = conn.cursor()
    c.execute("SELECT * FROM produtos WHERE nome LIKE '%Cerveja%' OR icone = '🍺'")
    r = [dict(x) for x in c.fetchall()]; conn.close(); return r


# 1) criado uma vez, com os valores certos
p = produtos()
assert len(p) == 1, p
p = p[0]
print('criado:', p['id'], p['nome'], p['tipo'], p['preco_atual'], p['unidade'],
      p['desconto_valor'], p['desconto_tipo'], p['limite_litros'])
assert (p['nome'], p['tipo'], p['unidade']) == ('Caixa de Cerveja 12 un', 'oleo', 'cx')
assert p['preco_atual'] == 120 and p['desconto_valor'] == 60 and p['desconto_tipo'] == 'fixo'
assert p['limite_litros'] == 1
assert p['id'] not in range(1, 10), 'id colidiu com produto padrão'
cerveja_id = p['id']

# 2) rodar init_db de novo não duplica
database.init_db(); database.init_db()
assert len(produtos()) == 1
print('init_db repetido: continua 1 produto')

# 3) renomeado pelo Master, não é recriado nem volta ao nome antigo
conn = database.get_db(); c = conn.cursor()
c.execute("UPDATE produtos SET nome = 'Caixa de Cerveja Skol 12 un' WHERE id = ?", (cerveja_id,))
conn.commit(); conn.close()
database.init_db()
ps = produtos()
assert len(ps) == 1 and ps[0]['nome'] == 'Caixa de Cerveja Skol 12 un'
print('renomear + init_db: não recria, mantém o nome novo')

# 4) aparece na lista de produtos do app
r = client.get('/api/produtos')
assert r.status_code == 200, r.get_data(as_text=True)[:200]
lista = r.get_json().get('produtos', r.get_json())
ach = [x for x in lista if x['id'] == cerveja_id]
assert ach and ach[0]['tipo'] == 'oleo', ach
print('na lista do app: sim, tipo', ach[0]['tipo'])

# 5) cupom de R$ 60,00 por caixa
r = client.post('/api/auth/cadastro', json={
    'cpf': '11144477735', 'nome': 'Motorista Teste', 'ocupacao': 'taxi',
    'tel': '11999999999', 'endereco': 'Rua dos Testes, 100 - Sao Paulo',
    'email': 'm@teste.com', 'senha': 'Senha123!', 'placa': 'ABC1234',
    'registro_tipo': 'condutax', 'registro_numero': 'ABC123',
    'foto_comprovante': _FOTO, 'aceita_promocoes': True, 'aceita_parceiros': True})
assert r.status_code == 201, r.get_json()
cid = client.post('/api/auth/login', json={'email': 'm@teste.com', 'senha': 'Senha123!'}).get_json()['cliente_id']

r = client.post('/api/cupom/gerar', json={'cliente_id': cid, 'produto_id': cerveja_id, 'quantidade': 1})
d = r.get_json()
assert r.status_code == 200, d
print('cupom:', {k: d.get(k) for k in ('desconto_por_unidade', 'quantidade_permitida', 'economia_total', 'preco_final_unitario')})
assert d['desconto_por_unidade'] == 60
assert d.get('economia_total') == 60, d
print('OK — tudo passou')
