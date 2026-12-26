"""Run or import a model module through a historical top-level filename."""
import runpy
import sys
from importlib import import_module
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
name = Path(__file__).stem
package = 'hanarabong.models'
if (Path(__file__).resolve().parent / 'tools' / (name + '.py')).is_file():
    package += '.tools'
target = f'{package}.{name}'
if __name__ == '__main__':
    runpy.run_module(target, run_name='__main__')
else:
    sys.modules[__name__] = import_module(target)
