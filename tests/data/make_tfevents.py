"""Rebuild tests/data/tb_run/events.out.tfevents.fixture with TensorBoard's own writer (pip install tensorboard).

The fixture has `train/loss` as TF1-style simple_value scalars and `eval/acc` as TF2-style tensor scalars, so the
reader is tested against both encodings written by the real library.
"""

from pathlib import Path

from tensorboard.compat.proto import event_pb2, summary_pb2, tensor_pb2, types_pb2
from tensorboard.summary.writer.record_writer import RecordWriter

out = Path(__file__).parent / "tb_run" / "events.out.tfevents.fixture"
out.parent.mkdir(exist_ok=True)
with open(out, "wb") as fh:
    w = RecordWriter(fh)
    w.write(event_pb2.Event(wall_time=1.0, file_version="brain.Event:2").SerializeToString())
    for step, loss in [(1, 2.5), (2, 1.25), (3, 0.875)]:
        s = summary_pb2.Summary(value=[summary_pb2.Summary.Value(tag="train/loss", simple_value=loss)])
        w.write(event_pb2.Event(wall_time=1.0 + step, step=step, summary=s).SerializeToString())
    for step, acc in [(1, 0.812), (2, 0.9345), (3, 0.9301)]:
        t = tensor_pb2.TensorProto(dtype=types_pb2.DT_FLOAT, float_val=[acc])
        s = summary_pb2.Summary(value=[summary_pb2.Summary.Value(tag="eval/acc", tensor=t)])
        w.write(event_pb2.Event(wall_time=10.0 + step, step=step, summary=s).SerializeToString())
    t = tensor_pb2.TensorProto(dtype=types_pb2.DT_DOUBLE, tensor_content=__import__("struct").pack("<d", 27.31))
    s = summary_pb2.Summary(value=[summary_pb2.Summary.Value(tag="eval/bleu", tensor=t)])
    w.write(event_pb2.Event(wall_time=20.0, step=3, summary=s).SerializeToString())
print(out)
