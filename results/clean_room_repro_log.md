# Round 4 clean-room reproduction

Started 2026-12-31T17:50:11.311270+00:00.
The isolated worktree mirrors the current working tree, including unpublished changes. It links staged data and uses the existing compress interpreter and locally staged upstream source trees. External downloads and fresh dependency installation are outside this run.


### `make -C /home/fzg/My_Projects/M2S_Compress/m2s-compress/src/m2s_compress/codecs/native`

```text
make: Entering directory '/home/fzg/My_Projects/M2S_Compress/m2s-compress/src/m2s_compress/codecs/native'
make: 'libm2s_codecs.so' is up to date.
make: Leaving directory '/home/fzg/My_Projects/M2S_Compress/m2s-compress/src/m2s_compress/codecs/native'
```

Exit status 0.
- Base commit `fd04d89175bba32348395b0f752022bfbf083561` (dirty=True).
- Python `/home/fzg/miniconda3/envs/compress/bin/python` 3.12.16.
- C++ compiler `g++ (Ubuntu 11.4.0-1ubuntu1~22.04.5) 11.4.0`.
- Source snapshot SHA-256 `421001cb955759c61b9f032c5136a412f9c9fa4af062acecf7b458dd7173f5e3`.
- Workspace native SHA-256 `1983d3b6ec82c1037bedfe9c72c892c459853b1b7193c11234f1d8edfd93555c`.
- Benchmark config SHA-256 `fb7a238ce3160ee7f37c0dc04c0e1ffea1401166fd047a0e03566e0b9d9bc2ae`.
- Dataset manifest SHA-256 `ed9d285d8aa3f0839856bff3bc5484c117d85f9b67c0a13db2423aab71fef0f2`.
- ALP commit `31ca0ed11c93c99d3f5b5c30e01a3e1c3832d3ce`.
- fpzip commit `9e8a61e2e8c404e2a21e3769109f9e349ed51f5f`.
- elf commit `64e0d6004be322d9d8eaf9931e371df202f1a0eb`.
- chimp commit `320d397157c7e0696b3c64dc1711fc17a3add3da`.

### `make -C /tmp/m2s_clean_room_check/src/m2s_compress/codecs/native`

```text
make: Entering directory '/tmp/m2s_clean_room_check/src/m2s_compress/codecs/native'
g++ -I../../../../third_party/ALP/include -I../../../../third_party/ALP/publication/source_code/include -I.fpzip_build -O3 -mavx2 -mfma -std=c++17 -fPIC -fno-fast-math -ffp-contract=off -fno-strict-aliasing -fwrapv -pthread -w -c ../../../../third_party/ALP/src/falp.cpp -o .alp_falp.o
g++ -I../../../../third_party/ALP/include -I../../../../third_party/ALP/publication/source_code/include -I.fpzip_build -O3 -mavx2 -mfma -std=c++17 -fPIC -fno-fast-math -ffp-contract=off -fno-strict-aliasing -fwrapv -pthread -w -c ../../../../third_party/ALP/src/fastlanes_ffor.cpp -o .alp_fastlanes_ffor.o
g++ -I../../../../third_party/ALP/include -I../../../../third_party/ALP/publication/source_code/include -I.fpzip_build -O3 -mavx2 -mfma -std=c++17 -fPIC -fno-fast-math -ffp-contract=off -fno-strict-aliasing -fwrapv -pthread -w -c ../../../../third_party/ALP/src/fastlanes_generated_ffor.cpp -o .alp_fastlanes_generated_ffor.o
g++ -I../../../../third_party/ALP/include -I../../../../third_party/ALP/publication/source_code/include -I.fpzip_build -O3 -mavx2 -mfma -std=c++17 -fPIC -fno-fast-math -ffp-contract=off -fno-strict-aliasing -fwrapv -pthread -w -c ../../../../third_party/ALP/src/fastlanes_generated_unffor.cpp -o .alp_fastlanes_generated_unffor.o
g++ -I../../../../third_party/ALP/include -I../../../../third_party/ALP/publication/source_code/include -I.fpzip_build -O3 -mavx2 -mfma -std=c++17 -fPIC -fno-fast-math -ffp-contract=off -fno-strict-aliasing -fwrapv -pthread -w -c ../../../../third_party/ALP/src/fastlanes_unffor.cpp -o .alp_fastlanes_unffor.o
mkdir -p .fpzip_build
sed 's/^extern_ fpzipError fpzip_errno;/extern_ thread_local fpzipError fpzip_errno;/' ../../../../third_party/fpzip/include/fpzip.h > .fpzip_build/fpzip.h
sed 's/^fpzipError fpzip_errno;/thread_local fpzipError fpzip_errno;/' ../../../../third_party/fpzip/src/error.cpp > .fpzip_build/error.cpp
g++ -I.fpzip_build -DFPZIP_FP=FPZIP_FP_INT -O3 -mavx2 -mfma -std=c++17 -fPIC -fno-fast-math -ffp-contract=off -fno-strict-aliasing -fwrapv -pthread -w -c .fpzip_build/error.cpp -o .fpzip_error.o
g++ -I.fpzip_build -DFPZIP_FP=FPZIP_FP_INT -O3 -mavx2 -mfma -std=c++17 -fPIC -fno-fast-math -ffp-contract=off -fno-strict-aliasing -fwrapv -pthread -w -c ../../../../third_party/fpzip/src/rcdecoder.cpp -o .fpzip_rcdecoder.o
g++ -I.fpzip_build -DFPZIP_FP=FPZIP_FP_INT -O3 -mavx2 -mfma -std=c++17 -fPIC -fno-fast-math -ffp-contract=off -fno-strict-aliasing -fwrapv -pthread -w -c ../../../../third_party/fpzip/src/rcencoder.cpp -o .fpzip_rcencoder.o
g++ -I.fpzip_build -DFPZIP_FP=FPZIP_FP_INT -O3 -mavx2 -mfma -std=c++17 -fPIC -fno-fast-math -ffp-contract=off -fno-strict-aliasing -fwrapv -pthread -w -c ../../../../third_party/fpzip/src/rcqsmodel.cpp -o .fpzip_rcqsmodel.o
g++ -I.fpzip_build -DFPZIP_FP=FPZIP_FP_INT -O3 -mavx2 -mfma -std=c++17 -fPIC -fno-fast-math -ffp-contract=off -fno-strict-aliasing -fwrapv -pthread -w -c ../../../../third_party/fpzip/src/read.cpp -o .fpzip_read.o
g++ -I.fpzip_build -DFPZIP_FP=FPZIP_FP_INT -O3 -mavx2 -mfma -std=c++17 -fPIC -fno-fast-math -ffp-contract=off -fno-strict-aliasing -fwrapv -pthread -w -c ../../../../third_party/fpzip/src/version.cpp -o .fpzip_version.o
g++ -I.fpzip_build -DFPZIP_FP=FPZIP_FP_INT -O3 -mavx2 -mfma -std=c++17 -fPIC -fno-fast-math -ffp-contract=off -fno-strict-aliasing -fwrapv -pthread -w -c ../../../../third_party/fpzip/src/write.cpp -o .fpzip_write.o
In file included from ../../../../third_party/ALP/include/alp.hpp:6,
                 from alp_official_wrapper.hpp:3,
                 from codecs_c_api.cpp:1:
../../../../third_party/ALP/include/alp/decoder.hpp:10:32: warning: unknown option after ‘#pragma GCC diagnostic’ kind [-Wpragmas]
   10 | #pragma GCC diagnostic ignored "-Wimplicit-int-float-conversion"
      |                                ^~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
../../../../third_party/ALP/include/alp/decoder.hpp:10:32: note: did you mean ‘-Wdeprecated-enum-float-conversion’?
In file included from ../../../../third_party/ALP/include/alp.hpp:7,
                 from alp_official_wrapper.hpp:3,
                 from codecs_c_api.cpp:1:
../../../../third_party/ALP/include/alp/encoder.hpp:28:32: warning: unknown option after ‘#pragma GCC diagnostic’ kind [-Wpragmas]
   28 | #pragma GCC diagnostic ignored "-Wimplicit-int-conversion"
      |                                ^~~~~~~~~~~~~~~~~~~~~~~~~~~
../../../../third_party/ALP/include/alp/encoder.hpp:28:32: note: did you mean ‘-Wno-int-conversion’?
In file included from ../../../../third_party/ALP/include/alp.hpp:9,
                 from alp_official_wrapper.hpp:3,
                 from codecs_c_api.cpp:1:
../../../../third_party/ALP/include/alp/rd.hpp:13:32: warning: unknown option after ‘#pragma GCC diagnostic’ kind [-Wpragmas]
   13 | #pragma GCC diagnostic ignored "-Wimplicit-int-conversion"
      |                                ^~~~~~~~~~~~~~~~~~~~~~~~~~~
../../../../third_party/ALP/include/alp/rd.hpp:13:32: note: did you mean ‘-Wno-int-conversion’?
make: Leaving directory '/tmp/m2s_clean_room_check/src/m2s_compress/codecs/native'
```

Exit status 0.

Rebuilt native SHA-256 `1983d3b6ec82c1037bedfe9c72c892c459853b1b7193c11234f1d8edfd93555c`.

### `/home/fzg/miniconda3/envs/compress/bin/python -m pytest -q`

```text
........................................................................ [ 13%]
........................................................................ [ 26%]
........................................................................ [ 39%]
........................................................................ [ 53%]
........................................................................ [ 66%]
........................................................................ [ 79%]
........................................................................ [ 92%]
.......................................                                  [100%]
543 passed in 3.00s
```

Exit status 0.

### `/home/fzg/miniconda3/envs/compress/bin/python scripts/verify_datasets.py --verify`

```text
ETTh1: PASS [17420, 7] 56acd88bf17b05aae0998425a44df544401c3627f875eb02ccf12d081bf56b6c
ETTm1: PASS [69680, 7] 7a68ab074fe48806c8f23790e066b644c757f83b20f1fb253d5240adec91631d
AppliancesEnergy: PASS [19735, 28] 80d2b9717db8e963a9b907362d45025735b85c49429c282d4eeabf7923834390
AirQualityUCI: PASS [9357, 13] 992c13d12cd2256d6f95d1eaf08a242086f53b6d9a88ca54ba84f3034bd8a104
BeijingAirQuality: PASS [35064, 11] 2d9e609417cb9cf60180cb9d312e88bac3fc5aad3a823d628d8aad8f7cfe271f
JenaClimate: PASS [420551, 14] ee1247c4b5c58412f1b719cd0e9d64995393afc033ed4676a30462d0464515c0
SyntheticDrift: PASS [16384, 16] b4edcd76d4ada7ce773aba8dfef38f5adff31da7c5410f746578671874dbf1c8
ETTh2: PASS [17420, 7] 951ba216246ff1b7480dd048091346d746a406b2fb1e6c312fcbdca4bd9a04d5
ETTm2: PASS [69680, 7] de23c4bdad2642e5ee1cde1bda6608a1112f11f7bf8c098a7d57dac0f86a4256
Weather: PASS [52696, 21] cfa48720051e4853251eb34b9ca5e432355a7da95cdad7762dcd66e6233f4bec
ExchangeRate: PASS [7588, 8] 405c3ce30209849ba2ddc55e329404bbdbc8e0f7e72e4611237e65fe62b532f6
NationalIllness: PASS [966, 7] 63deaaf75b70a9fd298d745381ae6e816ab25a23464ed898659958a6a5a55323
Electricity: PASS [26304, 321] f17b9e9b60e640bdd857af01d7d6bd6b5001435a0a75c6d25b51ba3938e36561
Traffic: PASS [17544, 862] b0d51d6caad9dc9d8928001a7a6ee28a3f2e5003456ddfd0684758f37d103b65
ElectricityLD: PASS [140256, 370] 0486a792e84c7d49ed502b95da9553260b4cc221a526c3143bdb5a9ce90e189f
UCIHydraulic: PASS [132300, 17] e20ec80636f113aef2d450ecbeaec2ea91a0436e42d130d45b3b082b2312d12c
UCIGasDrift: PASS [13910, 128] a9a17f7dc644ff785d0f7f2abac33fe44a364934f912b49eae044fc694125efe
UCIHARInertial: PASS [659136, 9] a3a23badcb31bdd7b9e6c2d2c108880f480d21b334a36bd89971dd32f597214a
Miranda_7ch: PASS [16384, 7] 8e69552da33b3c40d9caea59c87e773281fcd550f0e86781891964adbbb8cb10
Miranda_16ch: PASS [8192, 16] e4d3bddfd7c41339696c1ef679e805216f8d108fc5e56df4131be48847dadde9
S3D_11ch: PASS [16384, 11] 479983e615fe4a13224f88604554fb3eac071deecef2d55a1a40c9fa1f4e88d2
XGC_dpot_64ch: PASS [4096, 64] ec303976cca6ccb8e39b9f98735a4ce0c02cf3c7a8efa2efbcb8a185e80d1854
22/22 datasets passed
```

Exit status 0.

### `/home/fzg/miniconda3/envs/compress/bin/python scripts/verify_readme_numbers.py`

```text
PASS: both docs match 28 published CSVs and fig1–fig11 exist
```

Exit status 0.

### `/home/fzg/miniconda3/envs/compress/bin/python scripts/run_clean_room_repro.py --reencode-only`

```text
ETTh1: 975,520 B raw, 296,720 B compressed, bit exact, SHA-256 c4ffaf3b75c74fef6d0124282e6ca4b4cd576981a8fa7c087d83ac9ac19f19e3
ETTm1: 3,902,080 B raw, 1,095,981 B compressed, bit exact, SHA-256 84bc4bfb8bd3a772b01948f5a34a43efcfaf9d84c93cdc101fd03e03dad82056
AppliancesEnergy: 4,420,640 B raw, 1,420,208 B compressed, bit exact, SHA-256 1c404767793426a87f6b7b2d398bfb29f76cbfa5db35aeab1582feecc2925703
AirQualityUCI: 973,128 B raw, 166,471 B compressed, bit exact, SHA-256 91829b2ef8be6b7d6f6eb1a1243df8667581653563bbaab1e98698e0f94a224a
BeijingAirQuality: 3,085,632 B raw, 446,347 B compressed, bit exact, SHA-256 c7ef3e1ac9782f840eff49ca7afda782e9b4dcef51c64608b1aebe7177c91007
JenaClimate: 47,101,712 B raw, 6,348,114 B compressed, bit exact, SHA-256 d737b0fb1f3581eca3620ea78976998b1a6cb7849cc25aafc4862e664263da1e
SyntheticDrift: 2,097,152 B raw, 997,240 B compressed, bit exact, SHA-256 4af9ca6374871fe0ccf28da274d70164f8b77b7a26c96841e45e604faad915e0
ETTh2: 975,520 B raw, 309,693 B compressed, bit exact, SHA-256 898050a2f4503f77d4bb40a3a55326722475ca4709e233f1865f7febd25f8439
ETTm2: 3,902,080 B raw, 1,058,289 B compressed, bit exact, SHA-256 030caa0185dcdc96b988c640a6f6659a8a198149dc214aeeb448aa62efe991b8
Weather: 8,852,928 B raw, 1,218,236 B compressed, bit exact, SHA-256 fcea4246faaae55fce23395879ceac4a4d6e336cb94ff30a56113f1822faa66b
ExchangeRate: 485,632 B raw, 135,157 B compressed, bit exact, SHA-256 fd7cabf83f60dd89c1688526736a8733ef3f3e8e0fb9d00c41ed18183b5e880e
NationalIllness: 54,096 B raw, 22,240 B compressed, bit exact, SHA-256 b732249225a2c7e9ffeb5c75927a43c2dd6b232fefeb7e533a8a19a5b1f065ab
Electricity: 67,548,672 B raw, 10,768,201 B compressed, bit exact, SHA-256 9ec8e28407473c63fde7c4b91b7210155d68d98461fb5354e29dcce77a46a0ca
Traffic: 120,983,424 B raw, 20,449,192 B compressed, bit exact, SHA-256 29e30d4722db672107a335a87c530a974359704f9897467883c2e1afc34318f9
ElectricityLD: 415,157,760 B raw, 95,267,384 B compressed, bit exact, SHA-256 ca724017343b08703054ab451d1ee5d59e5389c679a14b0f369bc3754853c362
UCIHydraulic: 17,992,800 B raw, 2,847,019 B compressed, bit exact, SHA-256 511379a9bb0ff34f4a624bf9fb5813c00c3637a33b596049d1b3a85794a90d38
UCIGasDrift: 14,243,840 B raw, 5,323,032 B compressed, bit exact, SHA-256 102ea69d5e62671db21119e8d253c8b55608d2acb77c41f42ddb4176525638e0
UCIHARInertial: 47,457,792 B raw, 22,449,858 B compressed, bit exact, SHA-256 2bdfaa221853789c8516c0dab525fc148749d9863ec82338b18a1e8c3e2ca104
18/18 datasets, 760,210,408 B raw → 170,619,382 B compressed
```

Exit status 0.

### `/home/fzg/miniconda3/envs/compress/bin/python scripts/eval_granularity_tradeoff.py --datasets Weather --lengths 1024 65536 --output-dir /tmp/m2s_clean_room_check/granularity_smoke`

```text
Weather (52696, 21) / 1,024 rows complete
Weather (52696, 21) / 65,536 rows complete
```

Exit status 0.

**PASS**

Removed `/tmp/m2s_clean_room_check`.

Finished 2026-12-31T17:51:01.322302+00:00.
