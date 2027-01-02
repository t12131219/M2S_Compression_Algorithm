CXX := g++
ALP_DIR := ../../../../third_party/ALP
FPZIP_DIR := ../../../../third_party/fpzip
FPZIP_BUILD := .fpzip_build
CPPFLAGS := -I$(ALP_DIR)/include -I$(ALP_DIR)/publication/source_code/include -I$(FPZIP_BUILD)
CXXFLAGS := -O3 -mavx2 -mfma -std=c++17 -fPIC -flto -fno-semantic-interposition -fno-fast-math -ffp-contract=off -fno-strict-aliasing -fwrapv -pthread
ALP_SOURCES := $(wildcard $(ALP_DIR)/src/*.cpp)
ALP_OBJECTS := $(patsubst $(ALP_DIR)/src/%.cpp,.alp_%.o,$(ALP_SOURCES))
ALP_HEADERS := $(shell find $(ALP_DIR)/include $(ALP_DIR)/publication/source_code/include -name '*.hpp')

FPZIP_OBJECTS := $(addprefix .fpzip_,$(addsuffix .o,error rcdecoder rcencoder rcqsmodel read version write))
FPZIP_HEADERS := $(wildcard $(FPZIP_DIR)/src/*.h $(FPZIP_DIR)/src/*.inl $(FPZIP_DIR)/include/*.h)

libm2s_codecs.so: codecs_c_api.cpp $(wildcard *.hpp) $(ALP_HEADERS) $(ALP_OBJECTS) $(FPZIP_OBJECTS) $(FPZIP_HEADERS) Makefile
	@set -e; tmp=$$(mktemp ./libm2s_codecs.XXXXXX); trap 'rm -f "$$tmp"' EXIT; \
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) -shared codecs_c_api.cpp $(ALP_OBJECTS) $(FPZIP_OBJECTS) -pthread -ldl -o "$$tmp"; mv "$$tmp" $@

.alp_%.o: $(ALP_DIR)/src/%.cpp $(ALP_HEADERS) Makefile
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) -w -c $< -o $@

# Build a private C++ FPZIP variant with per-thread error state.
$(FPZIP_BUILD)/fpzip.h: $(FPZIP_DIR)/include/fpzip.h Makefile
	mkdir -p $(FPZIP_BUILD)
	sed 's/^extern_ fpzipError fpzip_errno;/extern_ thread_local fpzipError fpzip_errno;/' $< > $@

$(FPZIP_BUILD)/error.cpp: $(FPZIP_DIR)/src/error.cpp $(FPZIP_BUILD)/fpzip.h
	sed 's/^fpzipError fpzip_errno;/thread_local fpzipError fpzip_errno;/' $< > $@

.fpzip_error.o: $(FPZIP_BUILD)/error.cpp Makefile
	$(CXX) -I$(FPZIP_BUILD) -DFPZIP_FP=FPZIP_FP_INT $(CXXFLAGS) -w -c $< -o $@

.fpzip_%.o: $(FPZIP_DIR)/src/%.cpp $(FPZIP_HEADERS) $(FPZIP_BUILD)/fpzip.h Makefile
	$(CXX) -I$(FPZIP_BUILD) -DFPZIP_FP=FPZIP_FP_INT $(CXXFLAGS) -w -c $< -o $@

.PHONY: clean
clean:
	rm -f libm2s_codecs.so $(ALP_OBJECTS) $(FPZIP_OBJECTS)
	rm -rf $(FPZIP_BUILD)
