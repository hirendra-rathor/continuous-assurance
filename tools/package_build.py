"""Build current package contents and keep the resource namespace data-only."""

from pathlib import Path
import shutil

from setuptools.command.build_py import build_py
from setuptools.command.install_lib import install_lib


def top_level_packages(packages):
    return {name.partition(".")[0] for name in packages}


class RuntimeResourcesBuild(build_py):
    """Map live repository resources in editable installs and copy them in wheels."""

    def find_package_modules(self, package, package_dir):
        if package == "continuous_assurance_resources":
            return []
        return super().find_package_modules(package, package_dir)

    def run(self):
        # Setuptools copies current files without deleting obsolete modules. Clean
        # each owned output namespace so a repeated build cannot ship retired code.
        namespace_names = top_level_packages(self.packages)
        # Standalone builds also clean namespaces retired by earlier layouts.
        namespace_names.update(("tools", "corpus_service", "corpus_service_tools", "continuous_assurance_corpus_service"))
        targets = {Path(self.build_lib) / name for name in namespace_names}
        # The retired tools output still has a live checkout directory to protect.
        sources = {Path(self.get_package_dir(name)).resolve() for name in (*self.packages, "tools")}
        for output in targets:
            if not output.is_symlink() and any(source.is_relative_to(output.resolve()) for source in sources):
                raise ValueError(f"Build output overlaps package source: {output}")
        for output in targets:
            if output.is_symlink():
                output.unlink()
            elif output.exists():
                shutil.rmtree(output)
        target = Path(self.build_lib) / "continuous_assurance_resources"
        super().run()
        if not self.editable_mode:
            # Installed resources form one concrete package, so an unrelated
            # editable installation cannot merge additional namespace paths.
            target.mkdir(parents=True, exist_ok=True)
            (target / "__init__.py").write_text(
                '"""Resources shipped with this installation."""\n'
            )


class RuntimePackageInstall(install_lib):
    """Stage the declared packages even when an earlier build left other directories."""

    def install(self):
        files = []
        for name in sorted(top_level_packages(self.distribution.packages)):
            source = Path(self.build_dir) / name
            destination = Path(self.install_dir) / name
            files.extend(self.copy_tree(str(source), str(destination)))
        return files
