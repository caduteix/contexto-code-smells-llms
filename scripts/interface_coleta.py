"""Interface local para coleta experimental manual com registro automatico."""
import csv
import hashlib
import os
import tempfile
import webbrowser
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox

RAIZ = Path(__file__).resolve().parents[1]
PLATAFORMAS = {
    'chatgpt': 'https://chatgpt.com/',
    'gemini': 'https://gemini.google.com/app',
    'claude': 'https://claude.ai/new',
}
PENDENTES = {'pendente', 'pendente_validacao'}
EXTRAS = ['url_conversa', 'sha256_prompt', 'sha256_resposta']
OBRIGATORIOS = set('consulta_id plataforma identificador condicao repeticao ordem arquivo_prompt arquivo_resposta modelo modo pesquisador data_hora status observacoes'.split())


def agora():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def hash_bytes(b):
    return hashlib.sha256(b).hexdigest()


def caminho_local(relativo):
    p = (RAIZ / relativo).resolve()
    if not p.is_relative_to(RAIZ):
        raise ValueError('Caminho fora do projeto.')
    return p


def ler_csv(caminho):
    bruto = caminho.read_bytes()
    with caminho.open(encoding='utf-8-sig', newline='') as f:
        leitor = csv.DictReader(f)
        campos = list(leitor.fieldnames or [])
        linhas = list(leitor)
    if not OBRIGATORIOS.issubset(campos) or not linhas:
        raise ValueError('CSV vazio ou com colunas incorretas. Use o arquivo original do projeto, sem salvar pelo Excel.')
    if any(None in l or any(v is None for v in l.values()) for l in linhas):
        raise ValueError('CSV com linhas malformadas.')
    ids = [l['consulta_id'] for l in linhas]
    if len(ids) != len(set(ids)):
        raise ValueError('Identificadores duplicados no CSV.')
    for campo in EXTRAS:
        if campo not in campos:
            campos.append(campo)
        for linha in linhas:
            linha.setdefault(campo, '')
    return campos, linhas, bruto


def escrever_csv(caminho, campos, linhas, original):
    if caminho.read_bytes() != original:
        raise ValueError('CSV mudou desde a abertura. Reabra a coleta; nao execute duas ferramentas ao mesmo tempo.')
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8-sig', newline='', dir=caminho.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            w = csv.DictWriter(f, fieldnames=campos)
            w.writeheader()
            w.writerows(linhas)
        except Exception:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, caminho)
    finally:
        tmp.unlink(missing_ok=True)


def backup_csv(caminho, original):
    pasta = RAIZ / 'dados' / 'backups_coleta'
    pasta.mkdir(parents=True, exist_ok=True)
    nome = caminho.stem + '_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f') + '.csv'
    (pasta / nome).write_bytes(original)


class Coleta:
    def __init__(self, etapa, plataforma, modelo, modo, pesquisador):
        self.caminho = RAIZ / 'dados' / 'amostras' / f'registro_coleta_{etapa}.csv'
        self.campos, self.linhas, self.original = ler_csv(self.caminho)
        self.consultas = sorted((l for l in self.linhas if l['plataforma'] == plataforma), key=lambda l: int(l['ordem']))
        if not self.consultas:
            raise ValueError('Nenhuma consulta para esta plataforma.')
        self.modelo, self.modo, self.pesquisador = modelo, modo, pesquisador
        for l in self.consultas:
            p = caminho_local(l['arquivo_resposta'])
            if l['status'] == 'concluida':
                if not p.is_file():
                    raise ValueError('Resposta concluida ausente: ' + l['consulta_id'])
                if l['sha256_resposta'] and hash_bytes(p.read_bytes()) != l['sha256_resposta']:
                    raise ValueError('Resposta alterada: ' + l['consulta_id'])
                if l['modelo'] != modelo or l['modo'] != modo:
                    raise ValueError('Modelo/modo divergente do registro anterior: ' + l['modelo'] + ' / ' + l['modo'])
            elif l['status'] not in PENDENTES:
                raise ValueError('Ocorrencia exige revisao antes de continuar: ' + l['consulta_id'] + ' (' + l['status'] + ')')
            elif p.exists():
                raise ValueError('Resposta ja existe para consulta pendente. Nao repita: ' + l['consulta_id'])
        self.atual = None
        self.prompt = ''
        self.hash_prompt = ''
        self.avancar()
        if self.atual:
            backup_csv(self.caminho, self.original)

    def avancar(self):
        self.atual = next((l for l in self.consultas if l['status'] in PENDENTES), None)
        self.prompt = ''
        self.hash_prompt = ''
        if self.atual:
            bruto = caminho_local(self.atual['arquivo_prompt']).read_bytes()
            self.prompt = bruto.decode('utf-8-sig')
            if not self.prompt.strip():
                raise ValueError('Prompt vazio.')
            self.hash_prompt = hash_bytes(bruto)

    def salvar(self, resposta, observacao='', status='concluida'):
        if not self.atual or status not in {'concluida', 'falha_execucao', 'limite_utilizacao'}:
            raise ValueError('Nenhuma consulta ativa ou status invalido.')
        if status == 'concluida' and not resposta.strip():
            raise ValueError('Cole a resposta completa antes de salvar.')
        if resposta.strip() and resposta.strip() == self.prompt.strip():
            raise ValueError('O texto colado parece ser o prompt, nao a resposta.')
        if status != 'concluida' and not observacao.strip():
            raise ValueError('Descreva a ocorrencia.')
        if self.caminho.read_bytes() != self.original:
            raise ValueError('CSV alterado por outro programa. Feche a interface e reabra a coleta.')
        if hash_bytes(caminho_local(self.atual['arquivo_prompt']).read_bytes()) != self.hash_prompt:
            raise ValueError('Prompt alterado durante a coleta. Interrompa e revise.')
        l = self.atual
        p = caminho_local(l['arquivo_resposta'])
        if p.exists():
            raise ValueError('Resposta ja existente; nao sera sobrescrita.')
        antigo = l.copy()
        criado = False
        try:
            if resposta.strip():
                p.parent.mkdir(parents=True, exist_ok=True)
                with p.open('xb') as f:
                    criado = True
                    f.write(resposta.encode('utf-8'))
            l.update(modelo=self.modelo, modo=self.modo, pesquisador=self.pesquisador,
                     data_hora=agora(), status=status, observacoes=observacao,
                     sha256_prompt=self.hash_prompt,
                     sha256_resposta=hash_bytes(resposta.encode('utf-8')) if criado else '')
            escrever_csv(self.caminho, self.campos, self.linhas, self.original)
        except Exception:
            l.update(antigo)
            # Se o CSV falhar, preserve a resposta para recuperacao manual.
            if criado:
                raise RuntimeError('Resposta preservada em ' + str(p) + ', mas o CSV nao foi atualizado. Nao repita a consulta. Confira o registro antes de retomar.')
            raise
        self.original = self.caminho.read_bytes()
        self.atual = None
        if status == 'concluida':
            self.avancar()


class Interface:
    def __init__(self, root):
        self.root = root
        root.title('Coleta experimental | Code Smells')
        root.geometry('780x690')
        root.minsize(650, 630)
        self.coleta = None
        self.copiado = False
        painel = ttk.Frame(root, padding=18)
        painel.pack(fill='both', expand=True)
        ttk.Label(painel, text='Coleta experimental', font=('Segoe UI', 19, 'bold')).pack(anchor='w')
        ttk.Label(painel, text='Copie o prompt, envie em um novo chat, cole a resposta e salve.').pack(anchor='w', pady=(2,12))
        config = ttk.LabelFrame(painel, text='Configuracao da sessao', padding=10)
        config.pack(fill='x')
        config.columnconfigure(1, weight=1)
        config.columnconfigure(3, weight=1)
        self.etapa = tk.StringVar(value='piloto')
        self.plataforma = tk.StringVar(value='claude')
        self.modelo = tk.StringVar()
        self.modo = tk.StringVar(value='Padrao')
        self.pesquisador = tk.StringVar()
        self.entradas = []
        for i, (rotulo, var, opcoes) in enumerate([
            ('Etapa', self.etapa, ('piloto','principal')),
            ('Plataforma', self.plataforma, tuple(PLATAFORMAS)),
            ('Modelo exato', self.modelo, None),
            ('Modo', self.modo, None),
            ('Pesquisador', self.pesquisador, None),
        ]):
            r, c = divmod(i, 2); c *= 2
            ttk.Label(config, text=rotulo).grid(row=r, column=c, sticky='w', padx=4, pady=4)
            w = ttk.Combobox(config, textvariable=var, values=opcoes, state='readonly', width=18) if opcoes else ttk.Entry(config, textvariable=var)
            w.grid(row=r,column=c+1,sticky='ew',padx=4,pady=4)
            self.entradas.append((w, 'readonly' if opcoes else 'normal'))
        self.iniciar = ttk.Button(config, text='Iniciar / retomar', command=self.iniciar_coleta)
        self.iniciar.grid(row=2,column=2,columnspan=2,sticky='ew',padx=4,pady=4)
        self.progresso = ttk.Label(painel,text='Selecione a configuracao e inicie a coleta.')
        self.progresso.pack(anchor='w',pady=(14,4))
        self.barra = ttk.Progressbar(painel,maximum=100)
        self.barra.pack(fill='x')
        self.caso = ttk.Label(painel,text='Nenhuma consulta ativa',font=('Segoe UI',15,'bold'))
        self.caso.pack(anchor='w',pady=(12,2))
        self.detalhe = ttk.Label(painel,text='')
        self.detalhe.pack(anchor='w')
        botoes = ttk.Frame(painel); botoes.pack(fill='x',pady=8)
        self.copiar = ttk.Button(botoes,text='1. Copiar prompt',command=self.copiar_prompt)
        self.copiar.pack(side='left',expand=True,fill='x',padx=(0,5))
        self.abrir = ttk.Button(botoes,text='2. Abrir IA',command=lambda: webbrowser.open(PLATAFORMAS[self.plataforma.get()]))
        self.abrir.pack(side='left',expand=True,fill='x')
        ttk.Label(painel,text='3. Cole a resposta integral abaixo (Ctrl+V)').pack(anchor='w')
        self.resposta = tk.Text(painel,height=8,wrap='word',font=('Consolas',10),undo=True)
        self.resposta.pack(fill='both',expand=True,pady=(4,8))
        ttk.Label(painel,text='Observacoes (opcional)').pack(anchor='w')
        self.obs = ttk.Entry(painel); self.obs.pack(fill='x',pady=(3,8))
        self.salvar = ttk.Button(painel,text='4. Salvar e avancar',command=self.salvar_resposta)
        self.salvar.pack(fill='x',ipady=5)
        rodape = ttk.Frame(painel); rodape.pack(fill='x',pady=(8,0))
        self.falha = ttk.Button(rodape,text='Registrar problema',command=self.registrar_falha); self.falha.pack(side='left')
        self.parar = ttk.Button(rodape,text='Encerrar sessao',command=self.encerrar); self.parar.pack(side='right')
        self.msg = ttk.Label(painel,text='',wraplength=700); self.msg.pack(anchor='w',pady=(6,0))
        self.ativar(False)
        root.protocol('WM_DELETE_WINDOW',self.fechar)

    def ativar(self, ativa):
        for b in (self.copiar,self.abrir,self.salvar,self.falha,self.parar):
            b.configure(state='normal' if ativa else 'disabled')
        self.resposta.configure(state='normal' if ativa else 'disabled')
        self.obs.configure(state='normal' if ativa else 'disabled')
        self.iniciar.configure(state='disabled' if ativa else 'normal')
        for w, estado in self.entradas:
            w.configure(state='disabled' if ativa else estado)

    def iniciar_coleta(self):
        modelo, modo, pesquisador = (v.get().strip() for v in (self.modelo,self.modo,self.pesquisador))
        if not all((modelo,modo,pesquisador)):
            messagebox.showwarning('Configuracao','Preencha modelo exato, modo e pesquisador.'); return
        if not messagebox.askyesno('Confirmar revisao','Casos e prompts revisados? Modelo e modo conferidos? Use uma nova conversa por consulta, sem memoria ou ferramentas adicionais quando possivel.'):
            return
        try:
            self.coleta = Coleta(self.etapa.get(),self.plataforma.get(),modelo,modo,pesquisador)
            self.ativar(True)
            self.mostrar()
        except Exception as e:
            messagebox.showerror('Nao foi possivel iniciar',str(e))

    def mostrar(self):
        c = self.coleta
        feitas = sum(l['status']=='concluida' for l in c.consultas)
        self.progresso.configure(text=f'{feitas}/{len(c.consultas)} consultas concluidas')
        self.barra['value'] = feitas / len(c.consultas) * 100
        self.copiado = False
        if not c.atual:
            self.caso.configure(text='Sessao concluida' if feitas == len(c.consultas) else 'Sessao interrompida')
            self.detalhe.configure(text='Dados armazenados no projeto.')
            self.ativar(False)
            return
        l = c.atual
        self.caso.configure(text=f"{l['identificador']} - Condicao {l['condicao']}")
        self.detalhe.configure(text=f"Consulta {l['ordem']}/{len(c.consultas)} | {l['consulta_id']} | " + ('Metodo isolado' if l['condicao']=='A' else 'Metodo contextualizado'))
        self.resposta.delete('1.0','end'); self.obs.delete(0,'end')
        self.msg.configure(text='Copie o prompt e envie em uma nova conversa.')

    def copiar_prompt(self):
        self.root.clipboard_clear(); self.root.clipboard_append(self.coleta.prompt); self.root.update()
        self.copiado = True
        self.msg.configure(text='Prompt copiado. Abra um NOVO chat, cole e envie.')

    def salvar_resposta(self):
        resposta = self.resposta.get('1.0','end-1c')
        if not self.copiado:
            messagebox.showwarning('Prompt','Clique em Copiar prompt antes de salvar.'); return
        if not resposta.strip():
            messagebox.showwarning('Resposta','Cole a resposta integral.'); return
        if not messagebox.askyesno('Conferir consulta', 'A resposta pertence a ' + self.coleta.atual['consulta_id'] + '?'):
            return
        try:
            self.coleta.salvar(resposta,self.obs.get())
            self.mostrar()
            self.msg.configure(text='Resposta e CSV salvos. Copie o proximo prompt, se houver.')
        except Exception as e:
            messagebox.showerror('Atencao',str(e))
            if self.coleta.atual is None or caminho_local(self.coleta.atual['arquivo_resposta']).exists():
                self.ativar(False)

    def registrar_falha(self):
        obs = self.obs.get().strip()
        if not obs:
            messagebox.showwarning('Problema','Descreva o problema no campo Observacoes.'); return
        escolha = messagebox.askyesnocancel('Tipo de problema','Foi limite de utilizacao? Sim = limite; Nao = outra falha; Cancelar = voltar.')
        if escolha is None: return
        try:
            self.coleta.salvar(self.resposta.get('1.0','end-1c'),obs,'limite_utilizacao' if escolha else 'falha_execucao')
            self.mostrar()
            self.msg.configure(text='Ocorrencia registrada. Revise antes de retomar.')
        except Exception as e:
            messagebox.showerror('Atencao',str(e))
            if self.coleta.atual is None or caminho_local(self.coleta.atual['arquivo_resposta']).exists():
                self.ativar(False)

    def encerrar(self):
        if self.resposta.get('1.0','end-1c').strip() and not messagebox.askyesno('Encerrar','Ha texto ainda nao salvo. Encerrar mesmo assim?'):
            return False
        self.coleta = None
        self.caso.configure(text='Sessao encerrada')
        self.detalhe.configure(text='As consultas salvas foram preservadas.')
        self.msg.configure(text='Clique em Iniciar / retomar para continuar.')
        self.ativar(False)
        return True

    def fechar(self):
        if not self.coleta or self.encerrar():
            self.root.destroy()


if __name__ == '__main__':
    root = tk.Tk()
    Interface(root)
    root.mainloop()
