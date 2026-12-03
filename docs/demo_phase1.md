# 第 1 阶段 CLI 演示

全部输入均为虚构 fixture。异物种先入账，以隔离仅有异背景回复的情形。

## 两项平行读数

```json
{
  "grade": "parallel_readouts_only",
  "missing": [
    "M_to_Y",
    "rescue"
  ],
  "claims": {
    "A_to_M": [
      "CLM-AM"
    ],
    "M_to_Y": [],
    "rescue": [],
    "A_to_Y": [
      "CLM-AY"
    ]
  },
  "conflicting": [],
  "context_differences": {}
}
```

## 加入 M 干预

```json
{
  "grade": "partial_mediation_evidence",
  "missing": [
    "rescue"
  ],
  "claims": {
    "A_to_M": [
      "CLM-AM"
    ],
    "M_to_Y": [
      "CLM-MY"
    ],
    "rescue": [],
    "A_to_Y": [
      "CLM-AY"
    ]
  },
  "conflicting": [],
  "context_differences": {}
}
```

## 只有异物种回复

```json
{
  "grade": "context_mismatch",
  "missing": [
    "rescue"
  ],
  "claims": {
    "A_to_M": [
      "CLM-AM"
    ],
    "M_to_Y": [
      "CLM-MY"
    ],
    "rescue": [],
    "A_to_Y": [
      "CLM-AY"
    ]
  },
  "conflicting": [],
  "context_differences": {
    "CLM-foreign": [
      "rescue",
      [
        "species"
      ]
    ]
  }
}
```

## 加入同背景回复

```json
{
  "grade": "mediation_supported",
  "missing": [],
  "claims": {
    "A_to_M": [
      "CLM-AM"
    ],
    "M_to_Y": [
      "CLM-MY"
    ],
    "rescue": [
      "CLM-rescue"
    ],
    "A_to_Y": [
      "CLM-AY"
    ]
  },
  "conflicting": [],
  "context_differences": {
    "CLM-foreign": [
      "rescue",
      [
        "species"
      ]
    ]
  }
}
```

## 反向读数与原证据并存

```json
{
  "grade": "contested",
  "supporting": [
    "CLM-MY"
  ],
  "opposing": [
    "CLM-opposite"
  ],
  "reason": {
    "CLM-MY": [
      "perturbation_gain",
      "increase",
      null
    ],
    "CLM-opposite": [
      "perturbation_gain",
      "decrease",
      null
    ]
  }
}
```

## 反证传递到中介评估

```json
{
  "grade": "contested",
  "missing": [],
  "claims": {
    "A_to_M": [
      "CLM-AM"
    ],
    "M_to_Y": [
      "CLM-MY",
      "CLM-opposite"
    ],
    "rescue": [
      "CLM-rescue"
    ],
    "A_to_Y": [
      "CLM-AY"
    ]
  },
  "conflicting": [
    "CLM-MY",
    "CLM-opposite"
  ],
  "context_differences": {
    "CLM-foreign": [
      "rescue",
      [
        "species"
      ]
    ]
  }
}
```
