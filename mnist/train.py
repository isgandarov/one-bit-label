"""Build the 101-tree MNIST reference from its public training split."""
import argparse
import hashlib
from pathlib import Path
import urllib.request

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier
from threadpoolctl import threadpool_limits

URL = "https://storage.googleapis.com/tensorflow/tf-keras-datasets/mnist.npz"
DATA_SHA = "731c5ac602752760c8e48fbffcf8c3b850d9dc2a2aedcf2cc48468fc17b673d1"
HASHES = {
    "nodes.bin": "9f7e6c7151d1a72515b1420e95541bd6c4100126bf94b892b44ecb87aa13d954",
    "offsets.bin": "0c63735456b63854fbd5b9146bfa55d12886b74e1c60bdecc37d9cf8ff749dd9",
    "images.bin": "6d87418db22cc8025d05968bec9bd5c3932904b23485740db143a061a2c9d161",
    "expected.bin": "bdfa826f7ee59f4d386c6a586f60960410c3bee2af8e5260c888e7cae66ac2e0",
}


def load_data(archive, out):
    if archive is None:
        archive = out / "mnist.npz"
        if not archive.exists():
            print("Downloading Keras MNIST", flush=True)
            with urllib.request.urlopen(URL, timeout=90) as response:
                data = response.read(12_000_000)
            if hashlib.sha256(data).hexdigest() != DATA_SHA:
                raise ValueError("Unexpected MNIST download")
            archive.write_bytes(data)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != DATA_SHA:
        raise ValueError("MNIST archive checksum mismatch")
    with np.load(archive, allow_pickle=False) as z:
        return (z["x_train"].reshape(60000, 784), z["y_train"],
                z["x_test"].reshape(10000, 784), z["y_test"])


def export_tree(estimator, classes):
    """Integer input x <= float threshold iff x <= floor(threshold)."""
    tree = estimator.tree_
    leaves = tree.children_left == -1
    values = tree.value[:, 0]
    if np.any(np.count_nonzero(values[leaves], axis=1) != 1):
        raise ValueError("A mixed leaf would invalidate the one-vote conversion")
    return np.column_stack((tree.feature, np.floor(tree.threshold),
                            tree.children_left, tree.children_right,
                            classes[values.argmax(axis=1)])).astype("<i4")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="use a local Keras mnist.npz")
    parser.add_argument("--out", default=Path("work"), type=Path)
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    x, y, test, truth = load_data(args.archive, args.out)
    forest = ExtraTreesClassifier(n_estimators=101, max_features="sqrt",
                                  random_state=271828, n_jobs=args.jobs)
    print("Fitting 101 Extra Trees on 60,000 training digits", flush=True)
    with threadpool_limits(limits=1):
        forest.fit(x, y)
        expected = forest.predict(test).astype("u1")
    trees = [export_tree(est, forest.classes_) for est in forest.estimators_]
    files = {
        "nodes.bin": np.vstack(trees),
        "offsets.bin": np.cumsum([0] + [len(t) for t in trees]).astype("<i4"),
        "images.bin": test,
        "expected.bin": expected,
    }
    # A different model is a different experiment. Check before exporting.
    for name, data in files.items():
        if hashlib.sha256(data.tobytes()).hexdigest() != HASHES[name]:
            raise ValueError(f"{name} differs from the reference. Check the pinned environment.")
    for name, data in files.items():
        data.tofile(args.out / name)
    print(f"Verified {len(files['nodes.bin']):,} nodes and all four SHA-256 digests")
    print(f"scikit-learn accuracy {np.mean(expected == truth):.2%} on the test split")


if __name__ == "__main__":
    main()
