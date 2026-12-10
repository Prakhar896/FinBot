import { createSystem, defaultConfig, defineConfig, defineRecipe } from "@chakra-ui/react"

const buttonRecipe = defineRecipe({
    base: {
        fontWeight: "bold",
        borderRadius: "20px",
    },
    variants: {
        variant: {
            FBPrimarySolid: {
                bg: "rgb(111, 235, 163)",
                color: "white",
                _hover: { bg: "primaryColour" },
            },
            FBPrimaryOutline: {
                border: '1px solid primaryColour',
                bg: 'white',
                color: 'primaryColour',
                _hover: { bg: "primaryColour", color: "white" },
            },
            FBSecondarySolid: {
                bg: "rgb(21, 44, 95)",
                color: "white",
                _hover: { bg: "secondaryColour" },
            },
            FBSecondaryOutline: {
                border: '1px solid secondaryColour',
                bg: 'white',
                color: 'secondaryColour',
                _hover: { bg: "secondaryColour", color: "white" },
            },
        }
    }
})
 
const textRecipe = defineRecipe({
    base: {
        fontFamily: 'Space Grotesk',
    },
    variants: {
        variant: {
            link: {
                color: "primaryColour",
                textDecoration: "underline"
            }
        }
    }
})


const config = defineConfig({
    theme: {
        tokens: {
            colors: {
                primaryColour: { value: "rgb(114, 218, 157)" },
                secondaryColour: { value: "rgb(15, 31, 66)" }
            },
        },
        recipes: {
            button: buttonRecipe,
            text: textRecipe
        }
    },
})

const system = createSystem(defaultConfig, config)

export default system;