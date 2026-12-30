CXX := g++
ALP_DIR := ../../../../third_party/ALP
FPZIP_DIR := ../../../../third_party/fpzip
CPPFLAGS := -I$(ALP_DIR)/include -I$(ALP_DIR)/publication/source_code/include -I$(FPZIP_DIR)/include
CXXFLAGS := -O3 -mavx2 -mfma -std=c++17 -fPIC -fno-fast-math -ffp-contract=off -fno-strict-aliasing -fwrapv
ALP_SOURCES := $(wildcard $(ALP_DIR)/src/*.cpp)
ALP_OBJECTS := $(patsubst $(ALP_DIR)/src/%.cpp,.alp_%.o,$(ALP_SOURCES))
ALP_HEADERS := $(shell find $(ALP_DIR)/include $(ALP_DIR)/publication/source_code/include -name '*.hpp')

FPZIP_OBJECTS := $(addprefix .fpzip_,$(addsuffix .o,error rcdecoder rcencoder rcqsmodel read version write))
FPZIP_HEADERS := $(wildcard $(FPZIP_DIR)/src/*.h $(FPZIP_DIR)/src/*.inl $(FPZIP_DIR)/include/*.h)

libm2s_codecs.so: codecs_c_api.cpp $(wildcard *.hpp) $(ALP_HEADERS) $(ALP_OBJECTS) $(FPZIP_OBJECTS) $(FPZIP_HEADERS) Makefile
	@set -e; tmp=$$(mktemp ./libm2s_codecs.XXXXXX); trap 'rm -f "$$tmp"' EXIT; \
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) -shared codecs_c_api.cpp $(ALP_OBJECTS) $(FPZIP_OBJECTS) -o "$$tmp"; mv "$$tmp" $@

.alp_%.o: $(ALP_DIR)/src/%.cpp $(ALP_HEADERS) Makefile
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) -w -c $< -o $@

.fpzip_%.o: $(FPZIP_DIR)/src/%.cpp $(FPZIP_HEADERS) Makefile
	$(CXX) -I$(FPZIP_DIR)/include -DFPZIP_FP=FPZIP_FP_INT -O3 -std=c++17 -fPIC -w -c $< -o $@

.PHONY: clean
clean:
	rm -f libm2s_codecs.so $(ALP_OBJECTS) $(FPZIP_OBJECTS)
