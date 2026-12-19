"""Copy the English language file into the wheel so serverless bundlers retain it."""
from importlib.metadata import distribution
from pathlib import Path
from shutil import copyfile
from setuptools import setup
from setuptools.command.build_py import build_py

class BuildWithEnglish(build_py):
    def run(self):
        super().run()
        pkg = distribution("tessdata.fast-eng")
        files = [pkg.locate_file(f) for f in pkg.files or [] if f.name == "eng.traineddata"]
        import tessdata
        files.append(Path(tessdata.data_path()) / "eng.traineddata")
        source = next(path for path in files if path.is_file())
        copyfile(source, Path(self.build_lib) / "sourced_ocr_data/eng.traineddata")

setup(cmdclass={"build_py": BuildWithEnglish})
