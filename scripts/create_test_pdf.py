"""生成含学术论文内容的测试 PDF"""
from fpdf import FPDF

pdf = FPDF()
pdf.add_page()

# 注册中文字体（使用系统字体）
# Windows 常用中文字体
font_paths = [
    "C:/Windows/Fonts/simsun.ttc",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simhei.ttf",
]

font_added = False
for fp in font_paths:
    try:
        pdf.add_font("CJK", "", fp, uni=True)
        font_added = True
        break
    except Exception:
        continue

# 标题
pdf.set_font("Helvetica", "B", 14)
pdf.cell(0, 10, "Attention Is All You Need", ln=True, align="C")
pdf.cell(0, 8, "A Novel Transformer Architecture for Sequence Modeling", ln=True, align="C")
pdf.ln(5)

# 作者
pdf.set_font("Helvetica", "", 10)
pdf.cell(0, 6, "Ashish Vaswani, Noam Shazeer, Niki Parmar, et al.", ln=True, align="C")
pdf.cell(0, 6, "Google Brain, Google Research", ln=True, align="C")
pdf.ln(5)

# Abstract
pdf.set_font("Helvetica", "B", 11)
pdf.cell(0, 7, "Abstract", ln=True)
pdf.set_font("Helvetica", "", 10)
pdf.multi_cell(0, 5,
    "The dominant sequence transduction models are based on complex recurrent or convolutional neural networks "
    "that include an encoder and a decoder. The best performing models also connect the encoder and decoder "
    "through an attention mechanism. We propose a new simple network architecture, the Transformer, based solely "
    "on attention mechanisms, dispensing with recurrence and convolutions entirely. Experiments on two machine "
    "translation tasks show that these models are superior in quality while being more parallelizable and "
    "requiring significantly less time to train. Our model achieves 28.4 BLEU on the WMT 2014 English-to-German "
    "translation task, improving over the existing best results, including ensembles, by over 2 BLEU. On the "
    "WMT 2014 English-to-French translation task, our model establishes a new single-model state-of-the-art "
    "BLEU score of 41.8 after training for 3.5 days on eight GPUs, a small fraction of the training costs "
    "of the best models from the literature."
)
pdf.ln(5)

# Introduction
pdf.set_font("Helvetica", "B", 11)
pdf.cell(0, 7, "1. Introduction", ln=True)
pdf.set_font("Helvetica", "", 10)
pdf.multi_cell(0, 5,
    "Recurrent neural networks, long short-term memory and gated recurrent neural networks in particular, "
    "have been firmly established as state of the art approaches in sequence modeling and transduction problems "
    "such as language modeling and machine translation. Numerous efforts have since continued to push the "
    "boundaries of recurrent language models and encoder-decoder architectures."
)
pdf.ln(3)

pdf.multi_cell(0, 5,
    "In this paper we propose the Transformer, a model architecture eschewing recurrence and instead relying "
    "entirely on an attention mechanism to draw global dependencies between input and output. The Transformer "
    "allows for significantly more parallelization and can reach a new state of the art in translation quality "
    "after being trained for as little as twelve hours on eight P100 GPUs."
)
pdf.ln(5)

# Method
pdf.set_font("Helvetica", "B", 11)
pdf.cell(0, 7, "2. Method: Transformer Architecture", ln=True)
pdf.set_font("Helvetica", "", 10)
pdf.multi_cell(0, 5,
    "The Transformer follows the overall architecture using stacked self-attention and point-wise, fully connected "
    "layers for both the encoder and decoder. The encoder is composed of a stack of N=6 identical layers. Each "
    "layer has two sub-layers: a multi-head self-attention mechanism, and a position-wise fully connected "
    "feed-forward network. We employ a residual connection around each of the two sub-layers, followed by layer "
    "normalization."
)
pdf.ln(3)

# 中文部分（如果字体可用）
if font_added:
    pdf.set_font("CJK", "", 11)
    pdf.cell(0, 7, "主要贡献：", ln=True)
    pdf.set_font("CJK", "", 10)
    pdf.multi_cell(0, 5,
        "本文提出了Transformer模型，完全基于注意力机制，摈弃了传统的循环和卷积结构。"
        "通过多头自注意力（Multi-Head Self-Attention）机制，模型能够并行处理序列数据，"
        "大幅提升了训练效率。实验结果表明，Transformer在WMT 2014英德翻译任务上达到了28.4的BLEU分数，"
        "在英法翻译任务上达到了41.8的BLEU分数，均创造了新的最优记录。"
    )
    pdf.ln(5)

# Results
pdf.set_font("Helvetica", "B", 11)
pdf.cell(0, 7, "3. Experimental Results", ln=True)
pdf.set_font("Helvetica", "", 10)
pdf.multi_cell(0, 5,
    "Table 1 summarizes the results of our experiments. On the WMT 2014 English-to-German translation task, "
    "the big transformer model outperforms the best previously reported models by more than 2.0 BLEU, "
    "establishing a new state-of-the-art BLEU score of 28.4. On the WMT 2014 English-to-French translation task, "
    "our big model achieves a BLEU score of 41.0, outperforming all of the previously published single models, "
    "at less than 1/4 the training cost of the previous state-of-the-art model."
)
pdf.ln(5)

# Conclusion
pdf.set_font("Helvetica", "B", 11)
pdf.cell(0, 7, "4. Conclusion", ln=True)
pdf.set_font("Helvetica", "", 10)
pdf.multi_cell(0, 5,
    "This work presented the Transformer, the first sequence transduction model based entirely on attention, "
    "replacing the recurrent layers most commonly used in encoder-decoder architectures with multi-headed "
    "self-attention. For translation tasks, the Transformer can be trained significantly faster than architectures "
    "based on recurrent or convolutional layers. We are excited about the future of attention-based models and "
    "plan to apply them to other tasks. Our code is available at https://github.com/tensorflow/tensor2tensor."
)

# 输出
import os
output_dir = r"d:\ai应用开发大作业\paper-reading-assistant\data\papers"
os.makedirs(output_dir, exist_ok=True)
output_path = os.path.join(output_dir, "attention_is_all_you_need.pdf")
pdf.output(output_path)
print(f"测试 PDF 已创建: {output_path}")
print(f"页数: {pdf.pages_count}")
