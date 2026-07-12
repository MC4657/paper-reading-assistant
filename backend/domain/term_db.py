"""
术语库 — 内置 CV/NLP/遥感 三领域术语，支持精确匹配 + 模糊匹配
"""
import logging
import re
from typing import Optional

logger = logging.getLogger(__name__)

# 内置术语库（CV / NLP / 遥感）
BUILTIN_TERMS = {
    # CV 领域
    "CNN": {
        "definition": "卷积神经网络（Convolutional Neural Network），一种包含卷积计算的前馈神经网络，广泛应用于图像识别、目标检测等计算机视觉任务。",
        "category": "CV",
        "related": ["ResNet", "VGG", "Transformer"],
    },
    "ResNet": {
        "definition": "残差网络（Residual Network），通过引入跳跃连接（skip connection）解决了深层网络的梯度消失问题，是计算机视觉领域的重要架构。",
        "category": "CV",
        "related": ["CNN", "DenseNet", "Transformer"],
    },
    "ViT": {
        "definition": "Vision Transformer，将 Transformer 架构应用于图像分类任务的模型，将图像分割为固定大小的 patch 作为输入序列。",
        "category": "CV",
        "related": ["Transformer", "CNN", "Self-Attention"],
    },
    "YOLO": {
        "definition": "You Only Look Once，一种实时目标检测算法，将目标检测问题转化为回归问题，单次前向传播即可预测边界框和类别概率。",
        "category": "CV",
        "related": ["目标检测", "SSD", "Faster R-CNN"],
    },
    "GAN": {
        "definition": "生成对抗网络（Generative Adversarial Network），由生成器和判别器组成的对抗训练框架，广泛应用于图像生成、风格迁移等任务。",
        "category": "CV",
        "related": ["VAE", "Diffusion Model", "图像生成"],
    },
    "Batch Normalization": {
        "definition": "批归一化，通过对每一层的输入进行归一化处理来加速深度网络训练，减少内部协变量偏移（Internal Covariate Shift）。",
        "category": "CV",
        "related": ["Layer Normalization", "Group Normalization"],
    },
    "Dropout": {
        "definition": "随机失活，一种正则化技术，训练时随机丢弃部分神经元以防止过拟合，测试时使用全部神经元。",
        "category": "CV",
        "related": ["正则化", "过拟合", "Batch Normalization"],
    },
    "ReLU": {
        "definition": "线性整流函数（Rectified Linear Unit），激活函数 f(x)=max(0,x)，解决了 sigmoid/tanh 的梯度消失问题，是深度神经网络中最常用的激活函数。",
        "category": "CV",
        "related": ["Leaky ReLU", "GELU", "激活函数"],
    },
    "Focal Loss": {
        "definition": "焦点损失函数，通过降低易分类样本的权重来解决目标检测中的类别不平衡问题，在 RetinaNet 中首次提出。",
        "category": "CV",
        "related": ["Cross Entropy", "RetinaNet", "类别不平衡"],
    },
    "IoU": {
        "definition": "交并比（Intersection over Union），衡量预测边界框与真实边界框重叠程度的指标，是目标检测中的核心评估指标。",
        "category": "CV",
        "related": ["目标检测", "NMS", "mAP"],
    },

    # NLP 领域
    "Transformer": {
        "definition": "基于自注意力机制的序列到序列模型，完全抛弃了 RNN 结构，通过多头注意力机制捕获长距离依赖，是现代 NLP 的基石架构。",
        "category": "NLP",
        "related": ["BERT", "GPT", "Self-Attention", "Attention Is All You Need"],
    },
    "BERT": {
        "definition": "Bidirectional Encoder Representations from Transformers，基于 Transformer 编码器的双向预训练语言模型，通过掩码语言模型（MLM）和下一句预测（NSP）进行预训练。",
        "category": "NLP",
        "related": ["Transformer", "GPT", "RoBERTa", "预训练"],
    },
    "GPT": {
        "definition": "Generative Pre-trained Transformer，基于 Transformer 解码器的自回归语言模型，通过大规模预训练和指令微调展现出强大的语言生成能力。",
        "category": "NLP",
        "related": ["Transformer", "BERT", "LLaMA", "大语言模型"],
    },
    "Self-Attention": {
        "definition": "自注意力机制，通过计算序列中每个位置与其他位置的注意力权重来捕获全局依赖关系，是 Transformer 的核心组件。",
        "category": "NLP",
        "related": ["Multi-Head Attention", "Transformer", "Cross-Attention"],
    },
    "Word Embedding": {
        "definition": "词嵌入，将词语映射到低维稠密向量空间的技术，使得语义相似的词在向量空间中距离相近。代表方法包括 Word2Vec、GloVe。",
        "category": "NLP",
        "related": ["Word2Vec", "GloVe", "BERT", "语义表示"],
    },
    "BLEU": {
        "definition": "双语评估替补（Bilingual Evaluation Understudy），基于 n-gram 精确匹配的机器翻译自动评估指标，范围 0-100。",
        "category": "NLP",
        "related": ["ROUGE", "METEOR", "机器翻译"],
    },
    "LoRA": {
        "definition": "低秩适应（Low-Rank Adaptation），一种参数高效微调（PEFT）方法，通过训练低秩矩阵来适配预训练模型，大幅减少微调参数量。",
        "category": "NLP",
        "related": ["PEFT", "Adapter", "微调"],
    },
    "RLHF": {
        "definition": "基于人类反馈的强化学习（Reinforcement Learning from Human Feedback），通过人类偏好数据训练奖励模型来指导语言模型优化，是 ChatGPT 的关键训练方法。",
        "category": "NLP",
        "related": ["PPO", "DPO", "对齐"],
    },
    "Tokenization": {
        "definition": "分词/标记化，将文本分割为最小语义单元（token）的过程。常见方法包括 BPE、WordPiece、SentencePiece。",
        "category": "NLP",
        "related": ["BPE", "WordPiece", "SentencePiece"],
    },
    "Perplexity": {
        "definition": "困惑度，衡量语言模型预测能力的指标，值越低表示模型对文本的预测能力越强。",
        "category": "NLP",
        "related": ["语言模型", "评估指标", "BLEU"],
    },

    # 遥感领域
    "Remote Sensing": {
        "definition": "遥感，通过非接触传感器远距离获取目标电磁波信息的技术，广泛应用于土地利用、环境监测、灾害评估等领域。",
        "category": "遥感",
        "related": ["GIS", "SAR", "多光谱", "高光谱"],
    },
    "SAR": {
        "definition": "合成孔径雷达（Synthetic Aperture Radar），利用雷达与目标的相对运动合成大孔径天线，实现高分辨率微波成像。",
        "category": "遥感",
        "related": ["InSAR", "PolSAR", "雷达遥感"],
    },
    "NDVI": {
        "definition": "归一化植被指数（Normalized Difference Vegetation Index），利用近红外和红光波段反射率计算植被覆盖度的常用遥感指数。",
        "category": "遥感",
        "related": ["植被指数", "EVI", "多光谱"],
    },
    "Semantic Segmentation": {
        "definition": "语义分割，对图像中每个像素进行分类的计算机视觉任务，在遥感中用于土地利用分类、建筑物提取等。",
        "category": "遥感",
        "related": ["U-Net", "DeepLab", "FCN", "实例分割"],
    },
    "Hyperspectral": {
        "definition": "高光谱成像，在数百个连续窄波段获取地物光谱信息的技术，可精细区分不同地物类型。",
        "category": "遥感",
        "related": ["多光谱", "光谱分析", "地物分类"],
    },
    "LiDAR": {
        "definition": "激光雷达（Light Detection and Ranging），通过发射激光脉冲测量目标距离和三维信息的技术，广泛用于地形测绘和三维建模。",
        "category": "遥感",
        "related": ["点云", "DEM", "三维重建"],
    },
    "GSD": {
        "definition": "地面采样距离（Ground Sample Distance），遥感影像中单个像素对应的地面实际距离，是衡量遥感影像空间分辨率的重要指标。",
        "category": "遥感",
        "related": ["空间分辨率", "像素", "遥感影像"],
    },
    "Change Detection": {
        "definition": "变化检测，通过对比不同时相的遥感影像来识别地表变化的技术，用于城市扩张、森林砍伐、灾害评估等。",
        "category": "遥感",
        "related": ["时间序列分析", "遥感影像", "分类"],
    },
    "Object Detection": {
        "definition": "目标检测，在遥感影像中定位和识别特定目标（如飞机、船舶、建筑物）的计算机视觉任务。",
        "category": "遥感",
        "related": ["YOLO", "Faster R-CNN", "DOTA"],
    },
    "Super-Resolution": {
        "definition": "超分辨率重建，通过算法提升遥感影像空间分辨率的技术，在保持细节的同时增加像素密度。",
        "category": "遥感",
        "related": ["SRCNN", "GAN", "影像增强"],
    },
}


class TermDB:
    """术语库管理器"""

    def __init__(self):
        self._terms = BUILTIN_TERMS
        self._terms_lower = {k.lower(): k for k in self._terms}

    def search(self, term: str) -> Optional[str]:
        """
        搜索术语

        Args:
            term: 术语名

        Returns:
            格式化的术语解释，或 None
        """
        # 精确匹配
        term_lower = term.lower().strip()
        if term_lower in self._terms_lower:
            return self._format_term(self._terms_lower[term_lower])

        # 模糊匹配（包含在术语名中）
        for key, original_key in self._terms_lower.items():
            if term_lower in key or key in term_lower:
                return self._format_term(original_key)

        return None

    def _format_term(self, key: str) -> str:
        """格式化术语输出"""
        info = self._terms[key]
        parts = [
            f"**{key}**",
            f"定义: {info['definition']}",
            f"领域: {info['category']}",
        ]
        if info.get("related"):
            parts.append(f"相关概念: {', '.join(info['related'])}")
        return "\n".join(parts)

    def get_all_terms(self) -> list[str]:
        """获取所有术语名"""
        return list(self._terms.keys())

    def get_categories(self) -> list[str]:
        """获取所有分类"""
        return list(set(t["category"] for t in self._terms.values()))


# 全局单例
term_db = TermDB()