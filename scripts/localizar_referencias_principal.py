"""Localiza candidatos a declaracoes; nao aprova referencias automaticamente."""
import csv
import json
import os
import re
from pathlib import Path
from urllib.request import Request, urlopen
from recuperar_referencias import localizar_membros
from recuperar_codigo import construir_url_codigo, baixar_codigo
from extrair_contexto import PARSER, TIPOS_CLASSE, percorrer_arvore, obter_nome, obter_texto

RAIZ = Path(__file__).resolve().parent.parent
AMOSTRAS = RAIZ / 'dados/amostras'
CODIGO = RAIZ / 'dados/codigo'
CACHE = RAIZ / 'dados/processados/cache_arvores'
# Hipoteses de tipos a verificar no fonte, nao resolucao semantica.
MAPA = {
'4691358': {'SyncException':'SyncException'},
'8132887': {'DatatypeRulesTestLanguagePackage':'eINSTANCE'},
'5752009': {'LogicalNode':'getType','TajoRuntimeException':'TajoRuntimeException','UnsupportedException':'UnsupportedException'},
'7094260': {'IntVector':'m_map m_firstFree'},
'4172212': {'WeightedDbEntityComparator':'WeightedDbEntityComparator','WeightedObjEntityComparator':'WeightedObjEntityComparator'},
'4523536': {'JSONWriter':'JSONWriter object key value array endArray endObject'},
'7769131': {'IndexableAdapter':'getNumRows getDimensionNames getMetricNames getRows','TransformableRowIterator':'moveToNext getPointer','RowPointer':'getRowNum','SegmentValidationException':'SegmentValidationException'},
'5250124': {'SLARegistrationQueryExecutor':'getInstance get','SLARegQuery':'GET_SLA_EXPECTED_VALUE_CONFIG','SLACalcStatus':'getId getSLARegistrationBean','SLARegistrationBean':'getExpectedDuration setExpectedDuration getExpectedEnd setExpectedEnd getExpectedStart setExpectedStart getSLAConfigMap addToSLAConfigMap getNominalTime setNominalTime','OozieClient':'SLA_DISABLE_ALERT'},
'6905182': {'XmlPullParserUtil':'getAttributeValue','TtmlNode':'ATTR_ID ATTR_TTS_ORIGIN ATTR_TTS_EXTENT ATTR_TTS_DISPLAY_ALIGN','Cue':'ANCHOR_TYPE_START ANCHOR_TYPE_MIDDLE ANCHOR_TYPE_END LINE_TYPE_FRACTION TEXT_SIZE_TYPE_FRACTIONAL_IGNORE_PADDING','Log':'w','Util':'toLowerInvariant','TtmlRegion':'TtmlRegion','TtsExtent':'width height','CellResolution':'rows'},
'4734605': {'HoodieTable':'getHoodieTable getActiveTimeline getMetaClient','HoodieTableMetaClient':'HoodieTableMetaClient getMetaPath getActiveTimeline','HoodieWriteConfig':'getBasePath','HoodieRollbackStat':'getSuccessDeleteFiles','HoodieMetrics':'getDurationInMs updateRollbackMetrics','AvroUtils':'convertRestoreMetadata serializeRestoreMetadata','HoodieActiveTimeline':'saveAsComplete getCleanerTimeline getRestoreTimeline','HoodieTimeline':'RESTORE_ACTION getCleanerTimeline getRestoreTimeline empty getInstants','HoodieDefaultTimeline':'empty getInstants','FSUtils':'deleteOlderRollbackMetaFiles','HoodieInstant':'HoodieInstant'},
'3961246': {'Consumer':'Consumer','ResumingConsumer':'ResumingConsumer'},
'6436372': {},'4246529': {},'5782292': {},'3811653': {},
'4933953': {'FileSystemProvider':'getPageInfo','WikiPage':'WikiPage setVersion setLastModified setAuthor setAttribute AUTHOR CHANGENOTE','WikiPageProvider':'LATEST_VERSION','WikiProvider':'LATEST_VERSION'},
'7905552': {'CommandRunnerParams':'getCell getConsole getExecutableFinder getKnownRuleTypesProvider getManifestServiceSupplier getFileHashCache getBuckEventBus getWatchman','Cell':'getFilesystem getBuckConfig','DefaultProjectBuildFileParserFactory':'DefaultProjectBuildFileParserFactory createBuildFileParser','DefaultTypeCoercerFactory':'DefaultTypeCoercerFactory','ParserPythonInterpreterProvider':'ParserPythonInterpreterProvider','ProjectFilesystem':'getRootPath','ProjectBuildFileParser':'getBuildFileManifest','BuildFileManifest':'getTargets','BuckEventBus':'post','Console':'getStdOut','FlushConsoleEvent':'FlushConsoleEvent','ExitCode':'SUCCESS'},
'4336814': {'DupsContainer':'isArrayTree getArrayTree getBTreeRedirect','JdbmTable':'getBTree getValueComparator getKeyComparator','ArrayTreeCursor':'ArrayTreeCursor','KeyBTreeCursor':'KeyBTreeCursor'},
'8919445': {'alter_table_with_cascade_result':'o1 o2 setO1IsSet setO2IsSet validate','InvalidOperationException':'InvalidOperationException read','MetaException':'MetaException read'},
'5328888': {'ValidationContext':'getProperty','PropertyValue':'asBoolean','PropertyDescriptor':'getDisplayName','CredentialsStrategy':'getName','Builder':'Builder subject valid explanation build'},
}
# Classes aninhadas que podem estar em arquivo com outro nome.
ARQUIVOS_EXTERNOS = {'Builder': ['ValidationResult.java'], 'SLARegQuery':['SLARegistrationQueryExecutor.java']}

def json_read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))

def arvore_repo(d):
    repo = re.fullmatch(r'git@github\.com:(.+?)\.git', d['repository']).group(1)
    commit = d['commit_hash']
    CACHE.mkdir(parents=True, exist_ok=True)
    cache = CACHE / (repo.replace('/', '_') + '_' + commit + '.json')
    if cache.exists():
        obj = json_read(cache)
    else:
        headers = {'User-Agent':'pesquisa-contexto-java','Accept':'application/vnd.github+json'}
        if os.environ.get('GITHUB_TOKEN'):
            headers['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']
        url = f'https://api.github.com/repos/{repo}/git/trees/{commit}?recursive=1'
        with urlopen(Request(url, headers=headers), timeout=60) as res:
            obj = json.load(res)
        cache.write_text(json.dumps(obj), encoding='utf-8')
    if obj.get('truncated'):
        print('AVISO: arvore truncada; caminhos ausentes nao provam ausencia.')
    return [x['path'] for x in obj['tree'] if x['type']=='blob' and x['path'].endswith('.java')]

def analisar(d, path, cache):
    path = '/' + path.lstrip('/')
    if path not in cache:
        if path == '/' + d['path'].lstrip('/'):
            raw = (CODIGO/d['caso_id']/'arquivo_original.java').read_bytes()
        else:
            raw = baixar_codigo(construir_url_codigo(repositorio=d['repository'],commit_hash=d['commit_hash'],caminho=path))
        code = raw.decode('utf-8-sig').encode('utf-8')
        tree = PARSER.parse(code)
        if tree.root_node.has_error:
            raise ValueError('Erro sintatico no arquivo')
        cache[path] = (code, tree)
    return cache[path]

def main():
    inventario = json_read(AMOSTRAS/'inventario_referencias_principal.json')
    with (AMOSTRAS/'amostra_principal.csv').open(encoding='utf-8-sig',newline='') as f:
        ids = {r['caso_id'] for r in csv.DictReader(f)}
    if len(ids)!=20 or ids!={d['caso_id'] for d in inventario} or len(inventario)!=20:
        raise ValueError('Inventario nao corresponde a amostra de 20 casos')
    saida=[]
    for d in inventario:
        caso=d['caso_id']; print('\n'+caso, flush=True)
        mapa=MAPA[caso.split('_')[0]]; cache={}
        try:
            paths=arvore_repo(d) if mapa else []
        except (OSError, ValueError, KeyError, AttributeError) as e:
            print('Falha na arvore:',e); paths=[]
        for classe, membros in mapa.items():
            nomes={classe+'.java',*ARQUIVOS_EXTERNOS.get(classe,[])}
            candidatos=sorted({d['path'].lstrip('/'),*(p for p in paths if p.rsplit('/',1)[-1] in nomes)})
            encontrados={m:[] for m in membros.split()}
            for path in candidatos:
                try:
                    code,tree=analisar(d,path,cache)
                    for cl in percorrer_arvore(tree.root_node):
                        if cl.type not in TIPOS_CLASSE or obter_nome(cl,code)!=classe: continue
                        for m in encontrados:
                            try: nodes=localizar_membros(cl,code,m)
                            except ValueError: continue
                            for n in nodes:
                                ini=n.start_point.row+1; fim=n.end_point.row+1
                                interna=(path.lstrip('/')==d['path'].lstrip('/') and d['classe']['linha_inicial']<=ini<=fim<=d['classe']['linha_final'])
                                encontrados[m].append({'arquivo':'/'+path.lstrip('/'),'linha':ini,'linha_final':fim,'status':'ja_na_classe' if interna else 'candidata','declaracao':obter_texto(n,code)})
                except (ValueError,OSError) as e:
                    print('Falha:',path,str(e),flush=True)
            for m, rs in encontrados.items():
                if not rs: rs=[{'status':'nao_localizada'}]
                for r in rs:
                    saida.append({'caso':caso,'classe':classe,'membro':m,'aprovar':'',**r})
        # As ocorrencias originais ficam no inventario, inclusive as nao mapeadas.
        print('Candidatos acumulados:',len(saida),flush=True)
    destino=AMOSTRAS/'candidatas_referencias_principal.json'
    destino.write_text(json.dumps(saida,ensure_ascii=False,indent=2),encoding='utf-8')
    print('\nArquivo:',destino)
    print('Nenhuma referencia foi aprovada automaticamente.')

if __name__=='__main__': main()
