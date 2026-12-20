# Modified for the Dobot E6 integration and private distribution.
# Copyright 2024 The HuggingFace Inc. team. All rights reserved.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from lerobot.teleoperators import TeleoperatorConfig

from .teleoperator import Teleoperator


def make_teleoperator_from_config(config: TeleoperatorConfig) -> Teleoperator:
    if config.type == "koch_leader":
        from .koch_leader import KochLeader

        return KochLeader(config)
    elif config.type == "so100_leader":
        from .so100_leader import SO100Leader

        return SO100Leader(config)
    elif config.type == "so101_leader":
        from .so101_leader import SO101Leader

        return SO101Leader(config)
    elif config.type == "so102_leader":
        from .so102_leader import SO102Leader

        return SO102Leader(config)
    elif config.type == "bi_so102_leader":
        from .bi_so102_leader import BiSO102Leader

        return BiSO102Leader(config)
    elif config.type == "bi_so100_leader":
        from .bi_so100_leader import BiSO100Leader

        return BiSO100Leader(config)

    elif config.type == "dobot_leader":
        from .dobot_leader.dobot_leader import DobotLeader

        return DobotLeader(config)

    elif config.type == "dobot_follower":
        from .dobot_leader.dobot_leader import DobotLeader

        return DobotLeader(config)

    else:
        raise ValueError(config.type)