// C++17. One image per call, eight independent tree paths in progress.
#include <algorithm>
#include <array>
#include <bitset>
#include <chrono>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <numeric>
#include <random>
#include <stdexcept>
#include <vector>
#ifdef __linux__
#include <sched.h>
#endif

namespace fs = std::filesystem;
using namespace std::chrono;
constexpr int images = 10000, pixels = 784, trees = 101, group = 8;
constexpr int passes = 6, block_size = 200;
using Image = std::array<uint8_t, pixels>;
using Votes = std::array<int, 10>;
using Row = std::array<int32_t, 5>;

void require(bool ok, const std::string& message) {
    if (!ok) throw std::runtime_error(message);
}

template<class T>
std::vector<T> load(const fs::path& file, size_t count) {
    std::ifstream in(file, std::ios::binary);
    std::vector<T> out(count);
    in.read(reinterpret_cast<char*>(out.data()), count * sizeof(T));
    require(in && in.peek() == EOF, "Missing file or unexpected length: " + file.string());
    return out;
}

struct Forest {
    std::array<int, trees> roots;
    std::vector<uint32_t> nodes;

    // Check preorder, then encode each split in one word. Left is next.
    // Right offsets are even since the left subtree has an odd node count.
    explicit Forest(const fs::path& dir) {
        auto offsets = load<int32_t>(dir / "offsets.bin", trees + 1);
        require(offsets[0] == 0, "Bad first offset");
        for (int t = 0; t < trees; ++t) {
            require(offsets[t+1] > offsets[t] && offsets[t+1] - offsets[t] <= 32767,
                    "Invalid tree size");
            roots[t] = offsets[t];
        }
        auto source = load<Row>(dir / "nodes.bin", offsets.back());
        nodes.resize(source.size());
        for (int t = 0; t < trees; ++t) {
            int base = roots[t], size = offsets[t+1] - base;
            std::vector<int> end(size);
            for (int i = size - 1; i >= 0; --i) {
                auto [feature, cut, left, right, digit] = source[base + i];
                require(0 <= digit && digit < 10, "Invalid digit");
                if (left == -1 && right == -1) {
                    nodes[base + i] = uint32_t(pixels + digit) << 22;
                    end[i] = i + 1;
                } else {
                    require(0 <= feature && feature < pixels && 0 <= cut && cut < 255,
                            "Invalid split");
                    require(left == i + 1 && left < right && right < size &&
                            right == end[left] && (right - i) % 2 == 0, "Invalid subtree");
                    nodes[base + i] = (uint32_t(feature) << 22) |
                                      (uint32_t(right - i) << 7) | uint32_t(cut);
                    end[i] = end[right];
                }
            }
            require(end[0] == size, "Unreachable nodes");
        }
    }
};

struct Audit {
    std::bitset<pixels> queried;
    int used = 0;
    Votes votes{};
};

// A strict lead preserves the winner even if all remaining votes go to one rival.
// For a tied final result the smallest digit wins, as in argmax.
template<bool Early, bool Inspect = false>
int classify(const Forest& forest, const Image& x, Audit* audit = nullptr) {
    Votes votes{};
    int used = 0;
    while (used < trees) {
        int count = std::min(group, trees - used);
        int position[group]{}, feature[group]{};
        std::copy_n(forest.roots.data() + used, count, position);
        bool moving;
        do {
            moving = false;
            for (int k = 0; k < group; ++k) {
                if (k >= count) break;
                uint32_t entry = forest.nodes[position[k]];
                int f = feature[k] = entry >> 22;
                if (f >= pixels) continue;
                if constexpr (Inspect) audit->queried.set(f);
                int right = (entry >> 7) & 32766;
                position[k] += x[f] <= (entry & 255) ? 1 : right;
                moving = true;
            }
        } while (moving);
        for (int k = 0; k < count; ++k) ++votes[feature[k] - pixels];
        used += count;
        if constexpr (Early) {
            int best = 0, second = 0;
            for (int v : votes) {
                second = std::max(second, std::min(best, v));
                best = std::max(best, v);
            }
            if (best > second + trees - used) break;
        }
    }
    if constexpr (Inspect) {
        audit->used = used;
        audit->votes = votes;
    }
    return int(std::max_element(votes.begin(), votes.end()) - votes.begin());
}

struct Record {
    int pass, block, slot, method, index, prediction;
    int64_t ns;
};

std::vector<Record> measure(const Forest& forest, const std::vector<Image>& x) {
    using Fn = int (*)(const Forest&, const Image&, Audit*);
    Fn methods[] = {classify<false>, classify<true>};
    std::vector<Record> log;
    log.reserve(2 * passes * images);
    volatile int warm = 0;
    for (auto fn : methods)
        for (int i = 0; i < 300; ++i) warm = fn(forest, x[i], nullptr);
    std::mt19937 rng(9254823);
    std::array<int, images> order;
    for (int p = 0; p < passes; ++p) {
        std::iota(order.begin(), order.end(), 0);
        std::shuffle(order.begin(), order.end(), rng);
        for (int start = 0; start < images; start += block_size) {
            int first = int(rng() & 1);
            for (int slot = 0; slot < 2; ++slot) {
                int method = first ^ slot;
                auto fn = methods[method];
                for (int i = 0; i < 12; ++i)
                    warm = fn(forest, x[order[(start + block_size + i) % images]], nullptr);
                for (int i = start; i < start + block_size; ++i) {
                    int index = order[i];
                    auto before = steady_clock::now();
                    int digit = fn(forest, x[index], nullptr);
                    auto ns = duration_cast<nanoseconds>(steady_clock::now() - before).count();
                    log.push_back({p, start / block_size, slot, method, index, digit, ns});
                }
            }
        }
    }
    (void)warm;
    return log;
}

int main(int argc, char** argv) try {
    require(argc == 3, "Usage: bench INPUT_DIR RESULT.csv|--check");
    fs::path dir(argv[1]), output(argv[2]);
    bool check_only = output == "--check";
    require(check_only || !fs::exists(output), "Please use a fresh output path");
    uint16_t one = 1;
    require(*reinterpret_cast<unsigned char*>(&one) == 1, "Little-endian host required");
#ifdef __linux__
    cpu_set_t available;
    if (sched_getaffinity(0, sizeof available, &available) == 0) {
        for (int i = 0; i < CPU_SETSIZE; ++i) if (CPU_ISSET(i, &available)) {
            CPU_ZERO(&available);
            CPU_SET(i, &available);
            if (sched_setaffinity(0, sizeof available, &available) == 0)
                std::cout << "Pinned to logical CPU " << i << '\n';
            break;
        }
    }
#endif
    Forest forest(dir);
    auto x = load<Image>(dir / "images.bin", images);
    std::vector<Record> log;
    if (!check_only) log = measure(forest, x);

    // Only now read the reference predictions. Count sites outside the timer.
    auto expected = load<uint8_t>(dir / "expected.bin", images);
    for (auto& r : log)
        require(r.prediction == expected[r.index], "Timed prediction mismatch");
    std::array<std::array<int, images>, 2> sites{};
    for (int i = 0; i < images; ++i) {
        Audit full, early;
        int a = classify<false, true>(forest, x[i], &full);
        int b = classify<true, true>(forest, x[i], &early);
        require(a == expected[i] && b == a, "Audit mismatch at image " + std::to_string(i));
        require((early.queried & ~full.queried).none(), "Invalid prefix");
        sites[0][i] = int(full.queried.count());
        sites[1][i] = int(early.queried.count());
        if (i == 3721) {
            require(sites[0][i] == 395 && sites[1][i] == 344 && early.used == 56 &&
                    early.votes == Votes{0,0,0,1,0,0,0,54,0,1}, "Example differs");
            std::cout << "Image 3721: 395 -> 344 sites, after 56 trees votes 0..9:";
            for (int v : early.votes) std::cout << ' ' << v;
            std::cout << '\n';
        }
    }
    int all = std::accumulate(sites[0].begin(), sites[0].end(), 0);
    int early = std::accumulate(sites[1].begin(), sites[1].end(), 0);
    std::cout << "Distinct site totals: " << all << " -> " << early << '\n';
    require(all == 3949357 && early == 3443192, "Site totals differ from reference");
    std::cout << "All 10000 predictions match. Timed calls: " << log.size() << '\n';
    if (!check_only) {
        std::ofstream out(output);
        out << "pass,block,slot,method,index,ns,prediction,pixels\n";
        for (auto& r : log) {
            out << r.pass << ',' << r.block << ',' << r.slot << ','
                << (r.method ? "early" : "full") << ',' << r.index << ',' << r.ns << ','
                << r.prediction << ',' << sites[r.method][r.index] << '\n';
        }
        out.close();
        require(bool(out), "Could not write CSV");
    }
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
