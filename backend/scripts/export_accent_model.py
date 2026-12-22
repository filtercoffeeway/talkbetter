"""Convert CommonAccent (MIT, Jzuluaga/accent-id-commonaccent_ecapa) to the ONNX file the app uses.

Only needed to rebuild the file. Needs its own environment, not the backend's:

    python3.12 -m venv /tmp/accent-venv
    /tmp/accent-venv/bin/pip install "torch<2.9" "torchaudio<2.9" speechbrain onnx
    # download embedding_model.ckpt and classifier.ckpt from the Hugging Face repo into <dir>
    /tmp/accent-venv/bin/python scripts/export_accent_model.py <dir> commonaccent-ecapa.onnx

Then put it in models/ next to the database (Pi: /var/lib/talkbetter/models/).
"""
import sys

import torch
from speechbrain.lobes.models.ECAPA_TDNN import ECAPA_TDNN, Classifier

FRAMES, MELS = 501, 80  # one 5-second window


class Accent(torch.nn.Module):
    def __init__(self, folder: str):
        super().__init__()
        # Settings from the model's hyperparams.yaml.
        self.embed = ECAPA_TDNN(
            MELS, activation=torch.nn.LeakyReLU, channels=[1024] * 4 + [3072],
            kernel_sizes=[5, 3, 3, 3, 1], dilations=[1, 2, 3, 4, 1],
            attention_channels=128, lin_neurons=192,
        )
        self.classify = Classifier(192, out_neurons=16)
        for part, name in ((self.embed, "embedding_model"), (self.classify, "classifier")):
            part.load_state_dict(torch.load(f"{folder}/{name}.ckpt", map_location="cpu", weights_only=True))

    def forward(self, feats):
        return self.classify(self.embed(feats)).squeeze(1)


if __name__ == "__main__":
    folder, out = sys.argv[1:3]
    torch.onnx.export(
        Accent(folder).eval(), torch.randn(1, FRAMES, MELS), out,
        input_names=["feats"], output_names=["cosines"], opset_version=17, dynamo=False,
    )
