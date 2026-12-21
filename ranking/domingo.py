"""Pipeline del domingo en un solo comando por pestana.

Uso (repite por cada pestana, con el panel abierto EN esa pestana):
  python -u domingo.py poder
  python -u domingo.py matanzas
  python -u domingo.py diario
  python -u domingo.py semanal
  python -u domingo.py informe      <- al final, calcula baremo + vrtx + correo
  python -u domingo.py vrtx         <- solo la tabla estilo VRTX (esfuerzo semanal)
"""
import sys, os, datetime, subprocess, glob
import bot

TAB2CSV = {'poder': 'poder', 'matanzas': 'matanzas', 'diario': 'diario', 'semanal': 'semanal'}


def run(cmd):
    print('>', ' '.join(cmd), flush=True)
    return subprocess.call([sys.executable, '-X', 'utf8', '-u'] + cmd)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    paso = sys.argv[1]
    if paso == 'informe':
        run(['informe_domingo.py'])
        run(['vrtx.py'])
        run(['gen_informe_img.py'])
        return
    if paso == 'vrtx':
        run(['vrtx.py'])
        return
    if paso not in TAB2CSV:
        print('pestanas validas:', ', '.join(TAB2CSV), '+ informe, + vrtx')
        return
    fecha = datetime.date.today().isoformat()
    hdir = os.path.join(bot.BASE_DIR, 'historial', fecha)
    run(['captura_tab.py', paso])
    tabdir = os.path.join(hdir, paso)
    run(['parse_ranking.py', tabdir, '--out', os.path.join(hdir, f'{paso}.csv')])
    print(f'listo {paso}. Falta alguna? -> repite con otra pestana, o `domingo.py informe`')


if __name__ == '__main__':
    main()
