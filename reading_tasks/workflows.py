"""On-demand task methods; common behavior is owned by reading_policy."""
from copy import deepcopy

from video_reader.common import ReaderError
from video_reader.reading_policy import DEFAULT_TOPICS, common_contract


VERSION = 5
COMMON_GUIDES = {
    'common': {
        'title': '通用任务与阅读交付',
        'use_when': '普通任务，或首次加载场景方法时所需的共用规则。',
        'common_topics': DEFAULT_TOPICS,
    },
    'records': {
        'title': '任务登记与留存',
        'use_when': '需要新建、更新、登记正式任务、成果或留存处置时。',
        'common_topics': ('records',),
    },
    'review': {
        'title': '校对与疑点接续',
        'use_when': '需要修改转录、保存语义校对或继续处理听辨疑点时。',
        'common_topics': ('review',),
    },
}

# Compatibility names remain usable, while concrete scenarios carry methods.
# Semantic "method" is shared with consumers; "steps" and "routes" are host-only.
RECIPES = {
    'question': {
        'kind': 'compatibility',
        'title': '定向问答',
        'use_when': '解释指定概念、问题或比较；普通问答也可直接使用common。',
        'scope': '围绕要解释的对象或比较用途组织，论证及作者意图可转argument。',
        'method': [
            '概念解释说明对象所指及与相近概念的关键区别。',
            '比较时在同一用途下对齐双方维度，指出哪些条件会改变答案；避免交两份互不对应的功能清单。',
        ],
        'output': ['概念的关键区别，或同用途、同维度的比较与条件化判断'],
        'acceptance': ['比较双方在对应维度下可对照，或概念边界已解释。'],
        'routes': [{'when': '判断论证、辨认推理跳跃或解释作者诉求', 'workflow_id': 'argument'}],
    },
    'learning': {
        'kind': 'compatibility',
        'title': '学习与操作参考',
        'use_when': '学习概念、机制或教程；整理内容笔记可选notes，界面效果和照做资料可选visual-guide。',
        'scope': '区分理解概念、追踪机制、整理来源笔记与建立操作参考的目标。',
        'method': [
            '概念学习以依赖关系和例子解释；机制学习用一次具体事件贯穿输入、状态更新、触发与输出。',
            '只在解释目标依赖时展开项目其它部分，避免把定向机制学习扩成全项目综述。',
        ],
        'output': ['概念关系及例子，或具体事件贯穿的机制链'],
        'acceptance': ['读者能解释关键关系或追踪目标事件，不仅得到术语列表。'],
        'routes': [
            {'when': '将来源内容整理为主题笔记，或在笔记基础上作受众迁移和应用分析', 'workflow_id': 'notes'},
            {'when': '保留视觉效果、整理可照做的操作或复现界面教程', 'workflow_id': 'visual-guide'},
        ],
    },
    'verification': {
        'kind': 'compatibility',
        'title': '观点与事实核查',
        'use_when': '核实片外主张、追溯原版；片内推理有效性可直接选argument。',
        'scope': '按请求区分片内论证、外部事实与作品溯源。',
        'method': [
            '事实核验先拆出可判定子项；数字保留统计对象、分母、时期和定义，再检查引用与推论是否同口径。',
            '跨来源调查从待判问题选证据。区分来源自述、静态实现和实际测量；同源转述只算一份依据。面向具体项目时用现行目标、约束和既有研究确定取证范围。',
            '寻找原版以同一作品为判定对象，联合署名、画面、时长和日期核对，区分原版、转载与相关作品。',
        ],
        'steps': ['外核由待判主张回溯一手资料；溯源先查简介、署名和转载线索，再追原作者入口。'],
        'output': ['按所需目标交付主张判定与口径，或作品入口与身份匹配依据'],
        'acceptance': ['关键统计口径能对应，或目标作品的身份匹配有具体依据；缺口逐项可定位。',
                       '重要判断、标题和表中说法均与证据强度相符。证据不足时交代会改变哪项结论及所缺材料。'],
        'handoff': '尚需片外资料时保留待核主张；尚需原版时保留作品身份线索及已排除候选。',
        'routes': [{'when': '只判断片内论据能否推出结论，或解释作者诉求', 'workflow_id': 'argument'}],
    },
    'trial': {
        'kind': 'compatibility',
        'title': '工具评估与复现',
        'use_when': '判断工具是否适合某用途，或按演示实际试用。',
        'alias_of': 'tool-evaluation',
        'routes': [{'when': '当前试用或采纳评估', 'workflow_id': 'tool-evaluation'}],
    },
    'translation': {
        'kind': 'compatibility',
        'title': '翻译与字幕',
        'use_when': '制作指定范围的连续译文、双语文本或时间轴字幕。',
        'scope': '按目标产物区分文本段落、双语对应与字幕cue。',
        'method': [
            '以语义完整的句群或对话轮次翻译，跨分包保持人物、指代、语气和本片术语一致。',
            '连续译文按原时间顺序衔接；双语按段对应；只有字幕才按cue断句并检查顺序和同步。',
        ],
        'steps': ['从既有校对及本片术语账接续；未定译词和指代回到对应声音邻域及必要画面。'],
        'output': ['约定范围的译文、双语文本或字幕，保持对应的段落与时间关系'],
        'acceptance': ['原文逐段有对应且无未说明的漏译；时间与段落组织满足所选产物。'],
        'handoff': '保留跨包未定的人物指代、术语和具体未译区间。',
    },
    'ideas': {
        'kind': 'compatibility',
        'title': '想法提取与迁移',
        'use_when': '保留具体做法，或将来源机制映射到用户指定项目。',
        'scope': '区分提取来源想法与适配目标项目，后者仅在请求需要时展开。',
        'method': [
            '提取项以所解问题、机制、条件和例子组成，避免把主题名称当作具体想法。',
            '要求迁移时建立来源机制、目标问题、适配条件和失配成本的对应；仅术语相似不足以支持照搬。',
        ],
        'steps': ['需要项目迁移时读取目标项目相关现状，再作机制映射。'],
        'output': ['具体机制与条件；明确要求迁移时附目标适配映射'],
        'acceptance': ['能说明每项做法解决什么、怎样起作用；迁移判断能对应目标约束。'],
    },
    'case': {
        'kind': 'compatibility',
        'title': '按目标规范收录案例',
        'use_when': '按已有案例库或知识库规范加工并收录。',
        'scope': '信息单位和顺序由真实目标模板决定。',
        'method': ['围绕实例的触发背景、具体交互过程、结果和适用条件，映射目标模板所需字段与来源。'],
        'steps': ['读取目标库已有模板或专属技能；复用它的案例选择及编排规则。'],
        'output': ['符合目标模板的实例及字段来源映射'],
        'acceptance': ['字段和材料粒度符合已读取的目标规范。'],
        'handoff': '目标模板尚未提供时，保留实例背景、过程、结果及所缺字段，供目标规范加工。',
    },
    'notes': {
        'kind': 'scenario',
        'title': '内容笔记与按需迁移',
        'use_when': '将来源内容整理成可复用笔记，并按请求附受众或用途迁移分析。',
        'scope': '来源笔记承担内容提取，迁移或应用分析仅在请求需要时追加；不把记笔记默认变成逐句转录或全面评测。',
        'method': [
            '基础整理直接写概念、观点、条件和做法，删去重复口语和无关内容。原片顺序清楚时可以沿用；保留理解与使用所需的理由、例子和限制。个人经验、测量结果及有争议的说法在对应内容旁注明来源。',
            '将后文的转折、反例和修正归回对应主题，说明它们怎样改变原结论；合并重复口播，不只采开场立场。',
            '短概览只负责导航，正文保留理解机制和取舍所需细节；需要分包时先写可并入正文的内容，最后衔接去重，避免二次摘要吃掉例子与条件。',
            '请求迁移时，将来源笔记与迁移分析分层组织；迁移项对应来源观点或做法、目标条件和可采用的最小做法及边界，避免泛泛建议或重复正文。',
            '面向指定受众时，按项目规模、投入方式、风险与协作条件判断哪些做法可保留、缩减或替代；不把受众身份直接等同经验或能力等级。',
        ],
        'steps': ['合并前对照所选范围的主题与末尾内容，补遗漏的关键主题或修正；视觉代码或图解影响理解时，再取对应源材料。'],
        'output': ['简短内容导航', '内容笔记：观点或做法、理由、关键例子与条件',
                   '按请求的迁移或应用分析：来源依据、适配条件、最小做法与边界'],
        'acceptance': ['重要主题及其关键转折、例子和条件进入正文，概览未代替内容。',
                       '理解或操作所需的数字与条件在正文可直接读到。必要源图紧贴相关内容，并可按图或时间锚点回查。',
                       '请求迁移时，建议能对应来源与目标条件，并说明相应做法的保留、缩减或替代；没有迁移要求时省略该部分。'],
    },
    'argument': {
        'kind': 'scenario',
        'title': '论证辨析与作者诉求',
        'use_when': '判断说法、辨认推理跳跃或解释作者诉求；需要跨来源调查时另取 verification。',
        'scope': '片内论证为主；按请求决定是否另需片外事实核验。',
        'method': [
            '为待判说法重建主张→所举材料→成立所需前提，检查材料支持的是具体演示、一般能力、机制归因还是更强结论。',
            '对跨不过去的推理指出缺少的具体前提或排他证据，不止写笼统的“证据不足”。',
            '问作者意图时先用作者明示的问题与目标解释，再区分进一步的动机归因。',
            '按用户待判问题组织，把关键推理及来源紧接对应判断；背景只保留影响推断的部分。',
        ],
        'steps': ['取主张附近的论据、条件、反例及概念转移邻域；依赖数值或画面的推断再补对应精确材料。'],
        'output': ['逐问题的判断及其支持范围', '主张、材料与隐含前提的最短关系', '若问作者意图，给出明示诉求与进一步解释'],
        'acceptance': ['能区分展示、解释与更强主张，说明支持范围及任何关键推理缺口；若问作者诉求，有对应解释。'],
    },
    'visual-guide': {
        'kind': 'scenario',
        'title': '视觉操作参考',
        'use_when': '保留视觉效果、建立可照做的操作参考，或实际复现界面教程。',
        'scope': '先区分仅视觉留存、操作说明和亲自复现；每种目的对应不同交付。',
        'method': [
            '仅视觉留存按所需效果或前后对照组织，跳过操作路径与逐步参数。',
            '需要操作说明时，按完成变化的顺序对应操作位置→动作→参数或内容→预期变化；只补影响该操作的前置状态。',
            '选图分别承担效果概览、操作辨识或前后比较职责，并紧贴所解释的动作或对照，避免以间隔截图画廊替代路径。',
            '需要精确参数时区分可辨认取值与效果示意，不从低清效果图推定精确色值。',
            '先展示结果概览或对照，再按需要给操作路径；把格式或环境限制放在受影响的步骤旁。',
        ],
        'steps': ['要求实际复现时，复用目标软件已有操作路径执行，并保留预期与真实终态的对照。'],
        'output': ['效果概览或前后对照', '需要操作说明时的动作—参数—结果路径', '要求复现时的真实终态对照'],
        'acceptance': ['视觉留存能辨认所需差异；操作参考能对应动作与结果；明确要求复现时有实际终态可比较。'],
    },
    'tool-evaluation': {
        'kind': 'scenario',
        'title': '按用途评估工具或复现演示',
        'use_when': '以真实试用判断是否采用，或验证选定演示承诺。',
        'scope': '按请求区分材料评估与实际试用；采纳评估围绕用途，演示复现围绕选定承诺及条件。',
        'method': [
            '将用户用途转成会改变采纳决定的关键行为；复现则列清选定承诺，不按功能菜单展开全面评测。',
            '为必要用例先确定真实输入→关键操作→预期行为→判定依据，再以执行结果更新判断。',
            '仅补影响结论的验证：依赖编辑迭代就验证该环节，依赖某项导出就验证该格式，不预设全功能或全异常测试。',
            '将实际用例的输入、动作、输出与结论对应，失败说明发生步骤及对目标用途的影响。',
            '先给目标用途下的采纳或复现判断，再给真实用例证据与必要使用路径。',
        ],
        'steps': ['需要实际验证时，优先复用工具现有专属技能、项目或官方操作路径，执行已选用例并保留真实输出。'],
        'output': ['目标用途下的判断及适用条件', '输入—动作—实际输出—判定', '影响判断的失败与必要使用路径'],
        'acceptance': ['若要求实际验证，关键行为已有执行结果并足以回答目标用途；缺少关键执行结果时仍属未完成。'],
    },
}


def workflow_list():
    """Disclose routing metadata, never all scenario bodies."""
    return deepcopy({
        'version': VERSION,
        'workflows': [
            {'id': key, 'kind': value['kind'], 'title': value['title'], 'use_when': value['use_when']}
            for key, value in RECIPES.items()
        ],
        'common_guides': [
            {'id': key, 'title': value['title'], 'use_when': value['use_when']}
            for key, value in COMMON_GUIDES.items()
        ],
    })


def workflow_show(workflow_id, include_common=True):
    """Load the named guide; scene-only requests may omit inherited topics."""
    if not isinstance(include_common, bool):
        raise ReaderError('include_common must be a boolean')
    if not isinstance(workflow_id, str) or workflow_id not in (*RECIPES, *COMMON_GUIDES):
        raise ReaderError('Unknown workflow_id; use workflow-list')
    if workflow_id in COMMON_GUIDES:
        value = {'kind': 'common', **COMMON_GUIDES[workflow_id]}
    else:
        value = RECIPES[workflow_id]
        if value.get('alias_of'):
            value = {**RECIPES[value['alias_of']], **value}
    topics = value.get('common_topics', DEFAULT_TOPICS)
    result = {'id': workflow_id, 'version': VERSION, **value, 'common_topics': list(topics)}
    # An explicitly requested common guide is the requested content itself,
    # not inherited background to suppress when loading an additional method.
    if include_common or workflow_id in COMMON_GUIDES:
        result['common'] = common_contract(topics=topics, audience='host')
    return deepcopy(result)


def consumer_contract(workflow):
    """Keep v1 snapshots readable; expose semantic methods, never host routing."""
    keys = ('id', 'version', 'scope', 'consumer_focus', 'output', 'acceptance', 'handoff')
    if workflow.get('version', 1) >= 2:
        keys += ('method',)
    return deepcopy({key: workflow[key] for key in keys if key in workflow})
