# Microsoft Phi Training Guide for zenERP Chatbot

This guide provides steps to fine-tune a Microsoft Phi-3-mini (or similar) model using the generated datasets.

## Pre-requisites

- Python 3.10+
- GPU with 12GB+ VRAM (for fine-tuning)
- Libraries: `transformers`, `peft`, `datasets`, `trl`, `bitsandbytes`, `accelerate`

## Datasets Provided

1. **phi_erp_dataset.jsonl**: FAQ-style instruction pairs for general ERP usage.
2. **text_to_sql_examples.jsonl**: Natural language to SQL mappings for business intelligence queries.

## Fine-tuning Strategy: QLoRA

We recommend using **QLoRA** (Quantized Low-Rank Adaptation) as it is memory efficient and maintains high performance for smaller models like Phi.

### 1. Installation
```bash
pip install -U transformers peft datasets trl bitsandbytes accelerate
```

### 2. Loading the Dataset
You can use the Hugging Face `datasets` library to load the JSONL files:
```python
from datasets import load_dataset

dataset = load_dataset('json', data_files={
    'train': ['phi_erp_dataset.jsonl', 'text_to_sql_examples.jsonl']
})
```

### 3. Formatting for Phi-3 (Instruct Prompt)
Phi-3 uses a specific chat template. Your training code should format the data like this:
```text
<|user|>
How do I create a sales order?<|end|>
<|assistant|>
To create a Sales Order: 1. Navigate to the Sales Module...<|end|>
```

### 4. Running the Training
Use the `SFTTrainer` from the `trl` library for supervised fine-tuning.

```python
from trl import SFTTrainer
from transformers import TrainingArguments

trainer = SFTTrainer(
    model=model,
    train_dataset=dataset['train'],
    dataset_text_field="text", # You need to map instruction/input/output to a single text field
    max_seq_length=1024,
    args=TrainingArguments(
        output_dir="./phi-erp-assistant",
        per_device_train_batch_size=4,
        gradient_accumulation_steps=4,
        learning_rate=2e-4,
        num_train_epochs=3,
        logging_steps=10,
        fp16=True,
    ),
)
trainer.train()
```

## Tips for Better Performance

- **Merge Datasets**: Combine the ERP FAQ and Text-to-SQL datasets for a well-rounded assistant.
- **SQL Schema Hook**: When testing the Text-to-SQL capability, always provide the schema in the system prompt or as part of the context to help the model generate accurate queries.
- **Quantization**: Use 4-bit quantization during training to save memory.
