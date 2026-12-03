# 第 1 阶段 CLI 演示

全部输入均为虚构 fixture。异物种先入账，以隔离仅有异背景回复的情形。

## 两项平行读数

```json
{
  "grade": "parallel_readouts_only",
  "unresolved_entity": [
    "A",
    "M",
    "Y"
  ],
  "ignored_events": {},
  "provisional_reasons": {
    "CLM-AM": [
      "declared_passage",
      "SRC-d1cfe280e280 行 2"
    ],
    "CLM-AY": [
      "declared_passage",
      "SRC-d1cfe280e280 行 3"
    ]
  },
  "missing": [
    "M_to_Y",
    "rescue"
  ],
  "excluded": {},
  "negative_evidence": [],
  "direction_check": {
    "A_to_M": {
      "CLM-AM": 1
    },
    "M_to_Y": {},
    "A_to_Y": {
      "CLM-AY": 1
    }
  },
  "provisional": true,
  "unverified_sources": [
    "SRC-d1cfe280e280"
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
  "unresolved_entity": [
    "A",
    "M",
    "Y"
  ],
  "ignored_events": {},
  "provisional_reasons": {
    "CLM-AM": [
      "declared_passage",
      "SRC-d1cfe280e280 行 2"
    ],
    "CLM-AY": [
      "declared_passage",
      "SRC-d1cfe280e280 行 3"
    ],
    "CLM-MY": [
      "declared_passage",
      "SRC-c9beaff18053 行 2"
    ]
  },
  "missing": [
    "rescue"
  ],
  "excluded": {},
  "negative_evidence": [],
  "direction_check": {
    "A_to_M": {
      "CLM-AM": 1
    },
    "M_to_Y": {
      "CLM-MY": 1
    },
    "A_to_Y": {
      "CLM-AY": 1
    }
  },
  "provisional": true,
  "unverified_sources": [
    "SRC-c9beaff18053",
    "SRC-d1cfe280e280"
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
  "unresolved_entity": [
    "A",
    "M",
    "Y"
  ],
  "ignored_events": {},
  "provisional_reasons": {
    "CLM-AM": [
      "declared_passage",
      "SRC-d1cfe280e280 行 2"
    ],
    "CLM-AY": [
      "declared_passage",
      "SRC-d1cfe280e280 行 3"
    ],
    "CLM-MY": [
      "declared_passage",
      "SRC-c9beaff18053 行 2"
    ]
  },
  "missing": [
    "rescue"
  ],
  "excluded": {
    "CLM-foreign": "context_mismatch:species"
  },
  "negative_evidence": [],
  "direction_check": {
    "A_to_M": {
      "CLM-AM": 1
    },
    "M_to_Y": {
      "CLM-MY": 1
    },
    "A_to_Y": {
      "CLM-AY": 1
    }
  },
  "provisional": true,
  "unverified_sources": [
    "SRC-c9beaff18053",
    "SRC-d1cfe280e280"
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
  "unresolved_entity": [
    "A",
    "M",
    "Y"
  ],
  "ignored_events": {},
  "provisional_reasons": {
    "CLM-AM": [
      "declared_passage",
      "SRC-d1cfe280e280 行 2"
    ],
    "CLM-AY": [
      "declared_passage",
      "SRC-d1cfe280e280 行 3"
    ],
    "CLM-MY": [
      "declared_passage",
      "SRC-c9beaff18053 行 2"
    ],
    "CLM-rescue": [
      "declared_passage",
      "SRC-17a329631f0a 行 2"
    ]
  },
  "missing": [],
  "excluded": {
    "CLM-foreign": "context_mismatch:species"
  },
  "negative_evidence": [],
  "direction_check": {
    "A_to_M": {
      "CLM-AM": 1
    },
    "M_to_Y": {
      "CLM-MY": 1
    },
    "A_to_Y": {
      "CLM-AY": 1
    }
  },
  "provisional": true,
  "unverified_sources": [
    "SRC-17a329631f0a",
    "SRC-c9beaff18053",
    "SRC-d1cfe280e280"
  ],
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
  "unresolved_entity": [
    "M",
    "Y"
  ],
  "primary_extraction_queue": {
    "supporting": [],
    "opposing": []
  },
  "unsigned_secondary": [],
  "supporting": [
    "CLM-MY"
  ],
  "opposing": [
    "CLM-opposite"
  ],
  "excluded": {},
  "ignored_events": {},
  "provisional_reasons": {
    "CLM-MY": [
      "declared_passage",
      "SRC-c9beaff18053 行 2"
    ],
    "CLM-opposite": [
      "declared_passage",
      "SRC-afdba94badcc 行 3"
    ]
  },
  "provisional": true,
  "unverified_sources": [
    "SRC-afdba94badcc",
    "SRC-c9beaff18053"
  ],
  "unsigned": [],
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
  "unresolved_entity": [
    "A",
    "M",
    "Y"
  ],
  "ignored_events": {},
  "provisional_reasons": {
    "CLM-AM": [
      "declared_passage",
      "SRC-d1cfe280e280 行 2"
    ],
    "CLM-AY": [
      "declared_passage",
      "SRC-d1cfe280e280 行 3"
    ],
    "CLM-MY": [
      "declared_passage",
      "SRC-c9beaff18053 行 2"
    ],
    "CLM-opposite": [
      "declared_passage",
      "SRC-afdba94badcc 行 3"
    ],
    "CLM-rescue": [
      "declared_passage",
      "SRC-17a329631f0a 行 2"
    ]
  },
  "missing": [],
  "excluded": {
    "CLM-foreign": "context_mismatch:species"
  },
  "negative_evidence": [],
  "direction_check": {
    "A_to_M": {
      "CLM-AM": 1
    },
    "M_to_Y": {
      "CLM-MY": 1,
      "CLM-opposite": -1
    },
    "A_to_Y": {
      "CLM-AY": 1
    }
  },
  "provisional": true,
  "unverified_sources": [
    "SRC-17a329631f0a",
    "SRC-afdba94badcc",
    "SRC-c9beaff18053",
    "SRC-d1cfe280e280"
  ],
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
