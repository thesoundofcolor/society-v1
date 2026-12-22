# Society V1: The Social Calculator

**A kinetic model of the social contract.**
*A system of interconnected variables that lets you explore and test how changes ripple through society.*

## Quick Navigation
Start here depending on what you're looking for:

- **Understanding the project (Complete overview):**  
  [Whitepaper](documents/whitepaper/Society_v1_whitepaper.pdf)

- **Variable definitions and Edge Weights:**  
  [Anatomy of the 42](documents/Anatomy_of_the_42/anatomy_of_the_42.pdf)

- **Mathematical architecture:**  
  Computational & Mathematical Architecture

- **Physical system design:**  
  Physical System Architecture

- **Contributing or reporting issues:**  
  [CONTRIBUTING.md](blob/main/CONTRIBUTING.md)

---

***Society V1 is a machine built to interact with a simulated abstraction of society.***

Society v1 is a physical control board designed to explore an experimental simulation of societal dynamics. At first glance it appears to be nothing more than a panel of sliders, motors, and indicator displays running some kind of arithmetic in software. 

In truth, it is something __stranger__: an instrument composed of 42 motorized sliders, each representing a conceptual force operating within society: poverty, agriculture, education, freedom of speech, and many others. Beneath the surface, these sliders are driven by a novel software architecture meticulously crafted to reflect how social forces cascade and interact. The weights of these influences are not formulated backwards from observed assumptions but rather grounded in, and inspired by, real empirical data.

Moving a slider does not simply adjust a number or trigger a preprogrammed response. It transforms the pressures acting across an interconnected system. When one variable shifts, the change in position becomes a "force"; the network responds, propagating influence and reshaping the vector state of the model. In short: Society V1 is a network of forces; it is a unique model of society.

The relationships between these variables are not arbitrarily chosen to produce a desirable outcome, though bias inevitably creeps in. Instead, the values of each weight are constructed from real-world data; aggregated empirical research, comparative statistics, peer-reviewed articles, and conservative reasoning; all of which is distilled together in order to approximate how real societal forces push and pull against one another. The research used to determine weights and modeling behavior is available to view and scrutinize in the [Research Repository](./research_repo).

Under the hood, the real-world data extracted from empirical research is combined with a bit of mathematical magic. Through the use of transformation matrices, conditional non-linear algebra, activation functions, and influence-shaping mechanisms, slider movements are translated into system-wide responses grounded in observable dynamics.

Of course, no machine can truly simulate a society. The complexity of human systems exceeds anything that can be captured in a finite model. Society V1 therefore approaches the problem through deliberate reduction: compressing vast social forces into structured relationships that can be manipulated and observed. 

Every day I sit between “this is impossible” and the fact that the math keeps suggesting it isn’t. The more I work through it, the more it hints that something real might actually come out of this if it’s done right. There is only one way to find out...

***Math Warning:*** A lot of this sounds abstract, but the math itself is fairly simple. Each societal force is an array of values, a distribution of weighted influences pointing to every other variable, normalized between -1 and 1. We organize these arrays into an [Influence Matrix](data/Influence_Matrix/Influence%20Matrix_print.pdf), which operates on the vector state of society. When we change a variable’s value by shifting it up or down, it transforms the system through matrix operations. The resulting transformation is passed through shaping functions to control how influence propagates and better reflect reality, then dampened to prevent runaway cascades and stabilize the system.

The result is an impossible device, a controller for interacting with an abstraction of society itself. A physical interface that lets us shift its gears and explore the consequences of even the smallest changes. 

This repository contains the research materials, documentation, and development artifacts supporting the Society V1 system.


__Examples of the Society V1 program__ *(Physical panel will include more asthetic elements and displays)*
![Panel Rendering](https://github.com/thesoundofcolor/society-v1/blob/main/images/Screenshots/demo_program_12.20.2026.png)

![Panel Rendering](https://github.com/thesoundofcolor/society-v1/blob/main/images/Screenshots/demo_program2_12.20.2026.png)


# Repository
This repository serves several functions:

- Transparency, providing visibility into the research sources and reasoning informing the model.
- Documentation, preserving definitions, conceptual boundaries, and methodological considerations for each variable.
- Development record, maintaining a versioned history of the system’s evolution.
- It should be understood as a working research archive rather than a finalized publication.

# Core Documents
The conceptual and technical foundations of Society V1 are described in the following primary documents:

- **[Whitepaper](documents/whitepaper/Society_v1_whitepaper.pdf)**
  - Overview of Society V1. For anyone unfamiliar with the project, start here.

- **[Anatomy of the 42](documents/Anatomy_of_the_42/anatomy_of_the_42.pdf)**  :  *Status: In Progress*
  - Defines each of the system’s variables: outlining conceptual scope, included and excluded components, measurement considerations, edge weights, and methodological notes.

- Computational & Mathematical Architecture (CMA)  :  *Status: Pending*
  - Describes the influence engine and mathematical framework governing interactions between variables within the model.

- Physical system Architecture (PSA)  :  *Status: Pending*
  - Physical construction details, circuit design, 3D modeling, and mechanical details.

# Repository Structure
The repository is organized into several major directories:

- `documents/`        Formal system documentation and conceptual descriptions
- `research_repo/`    Research sources and reference materials organized by variable
- `math/`             Mathematical modeling, including notes and derivations
- `engine/`           The influence engine; the part of SV1 that lives in software
- `design/`			  Hardware; embedded electronics and mechanical designs related to the physical features of SV1
- `notes/`            Working notes and exploratory ideas
- `images/`           Diagrams and visual materials
- `testing/`		  Safe place for testing things out, like simulations, code, math, etc. A sandbox directory.

~~archive/~~          ~~Historical drafts and deprecated materials~~

# Project Status
Society V1 is an ongoing research and development effort. Conceptual definitions, influence relationships, and supporting documentation may evolve as additional research and analysis are incorporated.

# Model Limitations
Society V1 is an experimental model intended to explore relationships between conceptual societal variables. It is not a predictive engine, nor should its outputs be interpreted as authoritative conclusions about real-world societies.

The model attempts to synthesize insights from research literature, empirical data, and disciplined reasoning into a structured system of interacting variables. However, any attempt to compress complex social phenomena into a finite set of parameters necessarily introduces simplifications, assumptions, and potential biases.

The purpose of the system is therefore exploratory rather than definitive. Its value lies in provoking questions, revealing possible interaction pathways, and encouraging deeper investigation into the dynamics of social systems.

This project is not meant to earn academic acclaim or appear in a scientific journal. Readers should treat the model as a conceptual instrument, a tool for thought, a profound simulation, or even as a kinetic sculpture, rather than a final description of reality.

It is based on scientific principles, but remains at its heart a scientific work of art.

# Authorship
Society V1 is currently developed by Evan Levy - a systems engineer with a background in embedded electronics, networking, and an inability to leave interesting problems alone. He fills the role of a single modeler synthesizing research across multiple disciplines in an attempt to construct a structured representation of societal dynamics.

Whether this individual remains sane by the time the project is complete remains uncertain.

This risk can be mitigated through the introduction of additional minds.

Please send help.

# Open Use
The materials in this repository are provided for research, discussion, exploration, and educational purposes. Readers are encouraged to examine the sources, question assumptions, improve the model, and have fun playing with society.

This is an open source project. Society belongs to society.