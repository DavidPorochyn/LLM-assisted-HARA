import src.vector_merge as vm

merger = vm.VectorMerger("openai:gpt-5-mini")

str = [
    "The car is red",
    "The automobile is red",
    "The chassis should be red",
    "The chassis should not be red",
    "The chassis might be red",
    "There are only two colors = {red, blue}. The car is not blue",
    "The car is blue",
    "The car is not red"
]

merged = merger.merge(str, threshold=0.6)

print("\n".join(merged))