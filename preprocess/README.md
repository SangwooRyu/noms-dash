# Preprocess

We used Phil9 sequence from [MVUB dataset](https://plenodb.jpeg.org/pc/microsoft)

Download the dataset and place it in {somewhere}/vv-video/{data_name}/frames/uncompressed/3

Modify path (data_root) in the files and run

```
python 1_downsample.py
python 2_extend_dataset.py
python 3_make_segments.py
python 4_make_mpd.py
```