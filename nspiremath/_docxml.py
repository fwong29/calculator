"""The stock ``Document.xml`` member of a .tns file.

This 304-byte blob is the already-processed (packed, deflated, encrypted)
``Document.xml`` that every minimal TI-Nspire document carries.  It is taken
verbatim from Luna (ndless-nspire/Luna 2.1.0, ``DEFAULT_PROCESSED_DOCUMENT_XML``
in ``src/main.rs``), which embeds it for the same reason: it is a capture from a
TI-produced document and does not decode with the scheme used for the problem
members, so it cannot be regenerated from source XML.

Luna is GPL-licensed; see NOTICE.md.
"""

import base64

from .tns import ProcessedMember

DOCUMENT_XML = ProcessedMember(base64.b64decode(
    "D87Y0oEGhltKSsXOqRby1R2oL24AIvLwwaYGd01+psA68Fx0uqpEYM1Y5nDXQPacF9zwlHe/"
    "yt73AgnJYrFd7yL6UTeggZFI4YNNrQgxLdDT4y1gqxPCmCvtOVsJJDmSLwx6TJV0kTsM9GDM"
    "cyfLB35/qReH4qyiO8ygxOOOifDAUZ/Cvs4oRcPUEZCm7FOg+1tGa0Gt6VO7l9ux0mji9jYP"
    "JjZ1m+kfSK3pKWcAWBnDwBJ2oEpz87HTCRjWBt2XJFM+IqT7glB7fBKITn1BgP5ykimH6FxW"
    "cv8pFoxCW4ubp9IIbdOY/5GpnvOTqC4csqlrat/2zi0VF85uwE+anA7fGY0t+mmfEdIgEuB5"
    "FAROYo8KKhhyWouAszyb1WdZS1FN4MM4KMPczTkiEoxAVQ=="
))

assert len(DOCUMENT_XML) == 304
