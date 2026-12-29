"""A settings backup as a user uploads it, and the upload itself, for the cases that restore one on a Mac daemon."""

import io
import zipfile

import httpx
from fake_mac_http import Left
from mac_matrix_files import rows_of, with_matrix
from mac_preset_rig import MacApi
from mac_rig import WIDE_FFT, MatrixSide

#: The rows of the backup's matrix, and the backup's config: apart from the captured one in one setting and its matrix.
ROWS = ("iir:type=peak;f=100", "iir:type=peak;f=200")
BACKUP = with_matrix(*rows_of(*ROWS), xml=WIDE_FFT, enabled="1")
#: A matrix half whose post leaves the whole backup in the file.
LANDS = MatrixSide(leaves=[Left(BACKUP)])


def archive(**members: bytes) -> bytes:
    """A settings archive holding each of ``members`` as ``<name>.xml`` at its root, and one filter beside them."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("data/impulse_0-0.wav", b"RIFF")
        for name, xml in members.items():
            z.writestr(f"{name}.xml", xml)
    return out.getvalue()


def upload(api: MacApi, data: bytes) -> httpx.Response:
    """What the app answers an upload of ``data`` with."""
    answer: httpx.Response = api.lanes.client.post("/api/restore", files={"cfgfile": ("backup", data)})
    return answer
